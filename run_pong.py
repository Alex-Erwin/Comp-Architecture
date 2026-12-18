#!/usr/bin/env python3
"""Two-board Pong runner for PINE64 Oz64 (Host = Board 1, Client = Board 2)."""

import argparse
import glob
import json
import os
import select
import signal
import socket
import sys
import termios
import time
import tty

from pong import (
    BALL_SIZE,
    HEIGHT,
    PADDLE_HEIGHT,
    WIDTH,
    PongGame,
)


# ---------------------------- Input Drivers ----------------------------

class KeyboardInput:
    """Non-blocking SSH keyboard input (W/S to move, R to restart, Q to quit)."""

    def __init__(self):
        self.fd = sys.stdin.fileno()
        self.old_settings = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        self._dir = 0
        self._dir_until = 0.0
        self.quit_requested = False

    def read(self):
        now = time.monotonic()
        restart = False
        # os.read (not sys.stdin.read) so queued key presses are never left in a buffer
        while select.select([self.fd], [], [], 0)[0]:
            ch = os.read(self.fd, 1).decode("ascii", "ignore").lower()
            if not ch:
                break
            if ch == "w":
                self._dir = -1
                self._dir_until = now + 0.18
            elif ch == "s":
                self._dir = 1
                self._dir_until = now + 0.18
            elif ch == "r":
                restart = True
            elif ch == "q":
                self.quit_requested = True
        if now > self._dir_until:
            self._dir = 0
        return self._dir, restart

    def close(self):
        termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old_settings)


class StickPlusKeyboard:
    """Joystick or buttons, with W/S/R/Q still working when a terminal is attached."""

    def __init__(self, device):
        self.device = device
        self.keys = KeyboardInput() if sys.stdin.isatty() else None

    @property
    def quit_requested(self):
        return self.keys is not None and self.keys.quit_requested

    def read(self):
        direction, restart = self.device.read()
        if self.keys:
            key_dir, key_restart = self.keys.read()
            direction = direction or key_dir
            restart = restart or key_restart
        return direction, restart

    def close(self):
        if self.keys:
            self.keys.close()
        self.device.close()


class SarAdcInput:
    """Reads KY-023 analog VRy axis from Sophgo SARADC or Linux IIO + optional SW button."""

    def __init__(self, channel=1, deadzone=500, sw_chip=None, sw_line=-1):
        self.channel = channel
        self.deadzone = deadzone
        self.center = 2048
        self.quit_requested = False
        self._mode, self._path = self._discover_adc(channel)
        self._btn_req = None
        self._sw_line = sw_line
        if sw_chip and sw_line >= 0:
            self._init_button(sw_chip, sw_line)

    def _discover_adc(self, channel):
        cvi_paths = glob.glob("/sys/class/cvi-saradc/cvi-saradc*/device/cv_saradc")
        if cvi_paths:
            return ("cvi", cvi_paths[0])
        iio_paths = glob.glob(f"/sys/bus/iio/devices/iio:device*/in_voltage{channel}_raw")
        if iio_paths:
            return ("iio", iio_paths[0])
        raise RuntimeError(
            "No SARADC sysfs device found. Check /sys/class/cvi-saradc or use --input keyboard/gpio."
        )

    def _init_button(self, chip_path, line):
        import gpiod
        from gpiod.line import Bias, Direction

        self._btn_req = gpiod.request_lines(
            chip_path,
            consumer="pong-btn",
            config={line: gpiod.LineSettings(direction=Direction.INPUT, bias=Bias.PULL_UP)},
        )

    def _read_raw(self):
        if self._mode == "cvi":
            with open(self._path, "w") as f:
                f.write(str(self.channel))
            with open(self._path, "r") as f:
                return int(f.read().strip())
        with open(self._path, "r") as f:
            return int(f.read().strip())

    def read(self):
        val = self._read_raw()
        direction = 0
        if val < self.center - self.deadzone:
            direction = -1
        elif val > self.center + self.deadzone:
            direction = 1

        restart = False
        if self._btn_req is not None:
            from gpiod.line import Value

            restart = self._btn_req.get_value(self._sw_line) == Value.INACTIVE
        return direction, restart

    def close(self):
        if self._btn_req is not None:
            self._btn_req.release()


class GpioButtonInput:
    """Digital GPIO fallback using active-low buttons (Up, Down, optional Restart)."""

    def __init__(self, chip_path, up_line, down_line, restart_line=-1):
        import gpiod
        from gpiod.line import Bias, Direction

        self.quit_requested = False
        self.up_line = up_line
        self.down_line = down_line
        self.restart_line = restart_line
        settings = gpiod.LineSettings(direction=Direction.INPUT, bias=Bias.PULL_UP)
        cfg = {up_line: settings, down_line: settings}
        if restart_line >= 0:
            cfg[restart_line] = settings
        self._req = gpiod.request_lines(chip_path, consumer="pong-gpio", config=cfg)

    def read(self):
        from gpiod.line import Value

        up = self._req.get_value(self.up_line) == Value.INACTIVE
        down = self._req.get_value(self.down_line) == Value.INACTIVE
        restart = (
            self.restart_line >= 0
            and self._req.get_value(self.restart_line) == Value.INACTIVE
        )
        direction = (-1 if up else 0) + (1 if down else 0)
        return direction, restart

    def close(self):
        self._req.release()


# ---------------------------- Display Drivers ----------------------------

class TerminalDisplay:
    """ASCII renderer for testing over SSH."""

    COLS = 64
    ROWS = 20

    def __init__(self):
        sys.stdout.write("\033[2J\033[?25l")
        sys.stdout.flush()

    def render(self, game, status_text=""):
        grid = [[" " for _ in range(self.COLS)] for _ in range(self.ROWS)]
        for r in range(self.ROWS):
            if r % 2 == 0:
                grid[r][self.COLS // 2] = ":"

        lp_top = game.left_paddle_y * self.ROWS // HEIGHT
        rp_top = game.right_paddle_y * self.ROWS // HEIGHT
        p_rows = max(2, PADDLE_HEIGHT * self.ROWS // HEIGHT)
        for offset in range(p_rows):
            if 0 <= lp_top + offset < self.ROWS:
                grid[lp_top + offset][2] = "|"
            if 0 <= rp_top + offset < self.ROWS:
                grid[rp_top + offset][self.COLS - 3] = "|"

        bx = max(0, min(self.COLS - 1, game.ball_x * self.COLS // WIDTH))
        by = max(0, min(self.ROWS - 1, game.ball_y * self.ROWS // HEIGHT))
        grid[by][bx] = "O"

        lines = [
            f"\033[H  P1: {game.score_left}   |   P2: {game.score_right}   [{status_text}]   (W/S move, R restart, Q quit)   ",
            "+" + "-" * self.COLS + "+",
        ]
        for row in grid:
            lines.append("|" + "".join(row) + "|")
        lines.append("+" + "-" * self.COLS + "+")
        if game.state == "game_over":
            lines.append(f"  *** {game.winner} WINS! Press R / joystick button to restart ***       ")
        else:
            lines.append(" " * 68)
        sys.stdout.write("\n".join(lines) + "\n")
        sys.stdout.flush()

    def close(self):
        sys.stdout.write("\033[?25h\n")
        sys.stdout.flush()


# ---------------------------- Optional Buzzer ----------------------------

class Buzzer:
    def __init__(self, chip_path=None, line=-1):
        self._req = None
        self._line = line
        self._off_at = 0.0
        if chip_path and line >= 0:
            import gpiod
            from gpiod.line import Direction, Value

            self._req = gpiod.request_lines(
                chip_path,
                consumer="pong-buzzer",
                config={line: gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.INACTIVE)},
            )

    def trigger(self, duration=0.05):
        if self._req is None:
            return
        from gpiod.line import Value

        self._req.set_value(self._line, Value.ACTIVE)
        self._off_at = time.monotonic() + duration

    def update(self):
        if self._req is not None and self._off_at > 0 and time.monotonic() >= self._off_at:
            from gpiod.line import Value

            self._req.set_value(self._line, Value.INACTIVE)
            self._off_at = 0.0

    def close(self):
        if self._req is not None:
            from gpiod.line import Value

            self._req.set_value(self._line, Value.INACTIVE)
            self._req.release()


# ---------------------------- Main Loops ----------------------------

def run_host(args, inp, disp, buzzer):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", args.port))
    sock.setblocking(False)
    peer_addr = (args.peer_ip, args.port)

    game = PongGame()
    p2_dir = 0
    p2_restart = False
    last_p2_rx = 0.0
    frame_dt = 1.0 / args.fps

    try:
        while not inp.quit_requested:
            t0 = time.monotonic()

            # Drain latest UDP input packet from Board 2
            if not args.solo:
                while True:
                    try:
                        raw, addr = sock.recvfrom(1024)
                        msg = json.loads(raw.decode("utf-8"))
                        p2_dir = max(-1, min(1, int(msg.get("dir", 0))))
                        if msg.get("btn"):
                            p2_restart = True
                        peer_addr = addr
                        last_p2_rx = time.monotonic()
                    except BlockingIOError:
                        break
                    except (ValueError, KeyError):
                        continue

            p1_dir, p1_restart = inp.read()

            if args.solo:
                # Simple AI paddle for solo testing on Board 1
                paddle_center = game.right_paddle_y + PADDLE_HEIGHT // 2
                if game.ball_y + BALL_SIZE // 2 < paddle_center - 8:
                    p2_dir = -1
                elif game.ball_y + BALL_SIZE // 2 > paddle_center + 8:
                    p2_dir = 1
                else:
                    p2_dir = 0
                status = "HOST SOLO"
            else:
                connected = last_p2_rx > 0 and (time.monotonic() - last_p2_rx) < 2.0
                if not connected:
                    p2_dir = 0
                status = "HOST LINKED" if connected else f"WAIT P2 ({args.peer_ip})"

            # The ball waits until both boards are connected
            if args.solo or connected:
                events = game.step(p1_dir, p2_dir, restart=(p1_restart or p2_restart))
            else:
                events = []
            p2_restart = False

            if "score_left" in events or "score_right" in events:
                buzzer.trigger(0.12)
            elif "paddle_hit" in events:
                buzzer.trigger(0.04)
            buzzer.update()

            # Broadcast authoritative state to Board 2
            if not args.solo:
                payload = json.dumps(game.to_state_dict(), separators=(",", ":")).encode("utf-8")
                try:
                    sock.sendto(payload, peer_addr)
                except OSError:
                    pass

            disp.render(game, status_text=status)

            elapsed = time.monotonic() - t0
            if elapsed < frame_dt:
                time.sleep(frame_dt - elapsed)
    finally:
        sock.close()


def run_client(args, inp, disp):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", args.port))
    sock.setblocking(False)
    host_addr = (args.peer_ip, args.port)

    game = PongGame()
    last_host_rx = 0.0
    frame_dt = 1.0 / args.fps

    try:
        while not inp.quit_requested:
            t0 = time.monotonic()

            p2_dir, p2_restart = inp.read()
            msg = json.dumps({"dir": p2_dir, "btn": 1 if p2_restart else 0}).encode("utf-8")
            try:
                sock.sendto(msg, host_addr)
            except OSError:
                pass

            # Drain latest game state from Board 1
            while True:
                try:
                    raw, _ = sock.recvfrom(2048)
                    state = json.loads(raw.decode("utf-8"))
                    game.apply_state_dict(state)
                    last_host_rx = time.monotonic()
                except BlockingIOError:
                    break
                except (ValueError, KeyError):
                    continue

            connected = last_host_rx > 0 and (time.monotonic() - last_host_rx) < 2.0
            status = "CLIENT LINKED" if connected else f"WAIT HOST ({args.peer_ip})"
            disp.render(game, status_text=status)

            elapsed = time.monotonic() - t0
            if elapsed < frame_dt:
                time.sleep(frame_dt - elapsed)
    finally:
        sock.close()


def build_args():
    p = argparse.ArgumentParser(description="Two-Board Oz64 Pong Runner")
    p.add_argument("--mode", choices=["host", "client"], required=True)
    p.add_argument("--peer-ip", default=None, help="IP of the other board")
    p.add_argument("--port", type=int, default=5005)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--solo", action="store_true", help="Host-only test mode with AI Player 2")
    p.add_argument("--display", choices=["terminal", "tft", "oled"], default="terminal")
    p.add_argument("--input", choices=["keyboard", "joystick", "buttons", "saradc", "gpio"], default="keyboard")
    p.add_argument("--adc-channel", type=int, default=1)
    p.add_argument("--gpio-chip", default="/dev/gpiochip0")
    p.add_argument("--up-line", type=int, default=10)
    p.add_argument("--down-line", type=int, default=11)
    p.add_argument("--sw-line", type=int, default=-1)
    p.add_argument("--buzzer-chip", default="/dev/gpiochip0")
    p.add_argument("--buzzer-line", type=int, default=-1)
    p.add_argument("--spi-hz", type=int, default=8_000_000)
    p.add_argument("--spi-mode", type=int, choices=[0, 3], default=0)
    p.add_argument("--no-invert", action="store_true", help="TFT: use if colors look like a negative")
    p.add_argument("--flip", action="store_true", help="turn the picture upside down")
    p.add_argument("--joy-invert", action="store_true", help="swap joystick up and down")
    args = p.parse_args()
    if args.peer_ip is None:
        args.peer_ip = "192.168.10.2" if args.mode == "host" else "192.168.10.1"
    return args


def main():
    args = build_args()

    signal.signal(signal.SIGTERM, signal.default_int_handler)

    # The screen is set up first. If it fails, the game still runs in the terminal.
    disp = None
    if args.display == "tft":
        import oz64_hw
        try:
            disp = oz64_hw.TftDisplay(oz64_hw.Tft(
                args.spi_hz, args.spi_mode, invert=not args.no_invert, flip=args.flip))
        except (oz64_hw.HardwareError, OSError) as e:
            if not sys.stdout.isatty():
                sys.exit(f"Screen failed: {e}")
            print(f"Screen failed: {e}\nUsing the terminal instead.")
            time.sleep(3)
    elif args.display == "oled":
        import oz64_hw
        try:
            panel = oz64_hw.OledPanel(flip=args.flip)
            # The game shows on the OLED and, over SSH, in the terminal too
            disp = oz64_hw.OledDisplay(panel, TerminalDisplay() if sys.stdout.isatty() else None)
        except (oz64_hw.HardwareError, OSError) as e:
            if not sys.stdout.isatty():
                sys.exit(f"OLED failed: {e}")
            print(f"OLED failed: {e}\nUsing only the terminal.")
            time.sleep(3)

    if args.input in ("joystick", "buttons"):
        import oz64_hw
        try:
            inp = StickPlusKeyboard(oz64_hw.JoystickInput(args.joy_invert)
                                    if args.input == "joystick" else oz64_hw.ButtonInput())
        except (oz64_hw.HardwareError, OSError) as e:
            if not sys.stdin.isatty():
                sys.exit(f"Controls failed: {e}")
            print(f"Controls failed: {e}\nUsing the keyboard instead.")
            time.sleep(3)
            inp = KeyboardInput()
    elif args.input == "keyboard":
        inp = KeyboardInput()
    elif args.input == "saradc":
        inp = SarAdcInput(
            channel=args.adc_channel,
            sw_chip=args.gpio_chip if args.sw_line >= 0 else None,
            sw_line=args.sw_line,
        )
    else:
        inp = GpioButtonInput(args.gpio_chip, args.up_line, args.down_line, args.sw_line)

    if disp is None:
        disp = TerminalDisplay()

    buzzer = Buzzer(args.buzzer_chip, args.buzzer_line) if args.mode == "host" else Buzzer()

    try:
        if args.mode == "host":
            run_host(args, inp, disp, buzzer)
        else:
            run_client(args, inp, disp)
    except KeyboardInterrupt:
        pass
    finally:
        buzzer.close()
        disp.close()
        inp.close()


if __name__ == "__main__":
    main()