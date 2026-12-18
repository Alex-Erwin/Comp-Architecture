#!/usr/bin/env python3
"""Oz64 hardware layer for Pong: ST7796 screen, joystick and buttons.

Standard library only. All pins are HEADER pin numbers (1-26). Run with sudo.

    sudo python3 oz64_hw.py probe     find a broken screen wire
    sudo python3 oz64_hw.py id        ask the screen chip if it is awake
    sudo python3 oz64_hw.py screen    draw test colors
    sudo python3 oz64_hw.py oled      find and test the small OLED
    sudo python3 oz64_hw.py joystick  show UP / DOWN / CLICK live
"""

import fcntl
import os
import shutil
import struct
import subprocess
import sys
import threading
import time

# header pin -> (SoC pad, Linux GPIO number). gpiochip0 (A) = 480+, gpiochip1 (B) = 448+
HEADER = {
    3: ("B20", 468), 5: ("B21", 469), 7: ("B18", 466), 11: ("B11", 459),
    12: ("B19", 467), 13: ("B12", 460), 15: ("B22", 470), 16: ("A20", 500),
    18: ("A19", 499), 19: ("B13", 461), 21: ("B14", 462), 22: ("A18", 498),
    23: ("B15", 463), 24: ("B16", 464), 26: ("A28", 508),
}
SPI_FUNCS = {19: "SPI3_SDO", 21: "SPI3_SDI", 23: "SPI3_SCK", 24: "SPI3_CS_X"}

PIN_DC, PIN_RST = 16, 18
PIN_JOY_PLUS, PIN_JOY_GND, PIN_JOY_VRY, PIN_JOY_SW = 11, 13, 15, 12
PIN_PROBE = 22


class HardwareError(RuntimeError):
    pass


def set_function(pin, func=None):
    """Select what a header pin does (default: plain GPIO). False if no tool is installed."""
    pad = HEADER[pin][0]
    tool = shutil.which("duo-pinmux")
    if not tool:
        return False
    r = subprocess.run([tool, "-w", f"{pad}/{func or pad}"], capture_output=True, text=True)
    return r.returncode == 0 and "ERROR" not in r.stdout


class Pin:
    """One header pin through /sys/class/gpio."""

    ROOT = "/sys/class/gpio"

    def __init__(self, pin, direction):
        self.pin = pin
        num = HEADER[pin][1]
        path = f"{self.ROOT}/gpio{num}"
        try:
            if not os.path.isdir(path):
                with open(f"{self.ROOT}/export", "w") as f:
                    f.write(str(num))
                time.sleep(0.02)
            with open(f"{path}/direction", "w") as f:
                f.write(direction)
            self.fd = os.open(f"{path}/value", os.O_RDWR)
        except PermissionError:
            raise HardwareError("Permission denied. Run it with sudo.") from None
        except OSError as e:
            raise HardwareError(
                f"Header pin {pin} is busy or missing ({e.strerror}). "
                "Stop other Pong programs, or reboot the board."
            ) from None

    def set(self, v):
        os.pwrite(self.fd, b"1" if v else b"0", 0)

    def get(self):
        return os.pread(self.fd, 1, 0) == b"1"

    def close(self):
        # Left exported on purpose, so the screen's RST stays high after exit.
        os.close(self.fd)


# ---------------------------- SPI ----------------------------

class Spi:
    DEV = "spi3.0"
    SYS = "/sys/bus/spi"

    def __init__(self, hz=8_000_000, mode=0):
        self.hz = hz
        self._bind()
        try:
            self.fd = os.open(f"/dev/spidev{self.DEV[3:]}", os.O_RDWR)
        except PermissionError:
            raise HardwareError("Permission denied. Run it with sudo.") from None
        fcntl.ioctl(self.fd, 0x40016B01, struct.pack("B", mode))
        fcntl.ioctl(self.fd, 0x40016B03, struct.pack("B", 8))
        fcntl.ioctl(self.fd, 0x40046B04, struct.pack("I", hz))

    def _bind(self):
        node = f"/dev/spidev{self.DEV[3:]}"
        if os.path.exists(node):
            return
        dev = f"{self.SYS}/devices/{self.DEV}"
        if not os.path.isdir(dev):
            raise HardwareError(f"{self.DEV} does not exist on this image.")
        try:
            with open(f"{dev}/driver_override", "w") as f:
                f.write("spidev")
            if os.path.exists(f"{dev}/driver"):
                with open(f"{dev}/driver/unbind", "w") as f:
                    f.write(self.DEV)
            with open(f"{self.SYS}/drivers_probe", "w") as f:
                f.write(self.DEV)
        except PermissionError:
            raise HardwareError("Permission denied. Run it with sudo.") from None
        for _ in range(50):
            if os.path.exists(node):
                return
            time.sleep(0.02)
        raise HardwareError(f"{node} did not appear.")

    def write(self, data):
        for i in range(0, len(data), 4096):
            os.write(self.fd, data[i:i + 4096])

    def transfer(self, data, hz=None):
        import ctypes
        n = len(data)
        tx = ctypes.create_string_buffer(bytes(data), n)
        rx = ctypes.create_string_buffer(n)
        msg = struct.pack("=QQIIHBBBBBB", ctypes.addressof(tx), ctypes.addressof(rx),
                          n, hz or self.hz, 0, 8, 0, 0, 0, 0, 0)
        fcntl.ioctl(self.fd, 0x40206B00, msg)
        return rx.raw

    def close(self):
        os.close(self.fd)


# ---------------------------- Screen ----------------------------

INIT = [
    (0x01, b"", 0.15), (0x11, b"", 0.15),
    (0xF0, b"\xC3", 0), (0xF0, b"\x96", 0), (0x3A, b"\x55", 0), (0xB4, b"\x01", 0),
    (0xB6, b"\x80\x02\x3B", 0), (0xE8, b"\x40\x8A\x00\x00\x29\x19\xA5\x33", 0),
    (0xC1, b"\x06", 0), (0xC2, b"\xA7", 0), (0xC5, b"\x18", 0),
    (0xE0, bytes.fromhex("F0090B0604152F54423C1714181B"), 0),
    (0xE1, bytes.fromhex("E0090B0604032B43423B1614171B"), 0),
    (0xF0, b"\x3C", 0), (0xF0, b"\x69", 0),
]


def rgb(r, g, b):
    return struct.pack(">H", (r & 0xF8) << 8 | (g & 0xFC) << 3 | b >> 3)


BLACK, WHITE = rgb(0, 0, 0), rgb(255, 255, 255)
RED, GREEN, BLUE = rgb(255, 0, 0), rgb(0, 255, 0), rgb(0, 0, 255)
GREY, P1_COLOR, P2_COLOR = rgb(90, 90, 90), rgb(0, 255, 180), rgb(255, 140, 0)


class Tft:
    W, H = 480, 320

    def __init__(self, hz=8_000_000, mode=0, invert=True, flip=False, spi=None, dc=None, rst=None):
        if spi is None:
            for p, fn in SPI_FUNCS.items():
                set_function(p, fn)
            set_function(PIN_DC)
            set_function(PIN_RST)
        self.dc = dc or Pin(PIN_DC, "high")
        self.rst = rst or Pin(PIN_RST, "high")
        self.spi = spi or Spi(hz, mode)
        for level, wait in ((1, 0.05), (0, 0.05), (1, 0.15)):
            self.rst.set(level)
            time.sleep(wait)
        for cmd, data, wait in INIT:
            self.command(cmd, data)
            if wait:
                time.sleep(wait)
        self.command(0x36, b"\xE8" if flip else b"\x28")
        self.command(0x21 if invert else 0x20)
        self.fill(BLACK)
        self.command(0x29)
        time.sleep(0.05)

    def command(self, cmd, data=b""):
        self.dc.set(0)
        self.spi.write(bytes([cmd]))
        if data:
            self.dc.set(1)
            self.spi.write(data)

    def blit(self, x, y, w, h, pixels):
        self.command(0x2A, struct.pack(">HH", x, x + w - 1))
        self.command(0x2B, struct.pack(">HH", y, y + h - 1))
        self.command(0x2C, pixels)

    def fill(self, color):
        self.blit(0, 0, self.W, self.H, color * (self.W * self.H))

    def close(self):
        self.spi.close()
        self.dc.close()
        self.rst.close()


# 5x7 letters, one string of 7 rows (5 bits each, hex) per character
FONT = {k: [int(v[i:i + 2], 16) for i in range(0, 14, 2)] for k, v in {
    "0": "0E11131519110E", "1": "040C040404040E", "2": "0E11010204081F", "3": "1F02040201110E",
    "4": "02060A121F0202", "5": "1F101E0101110E", "6": "0608101E11110E", "7": "1F010204080808",
    "8": "0E11110E11110E", "9": "0E11110F01020C", "A": "0E11111F111111", "B": "1E11111E11111E",
    "C": "0E11101010110E", "D": "1C12111111121C", "E": "1F10101E10101F", "F": "1F10101E101010",
    "G": "0E11101711110F", "H": "1111111F111111", "I": "0E04040404040E", "K": "11121418141211",
    "L": "1010101010101F", "M": "111B1515111111", "N": "11111915131111", "O": "0E11111111110E",
    "P": "1E11111E101010", "R": "1E11111E141211", "S": "0F10100E01011E", "T": "1F040404040404",
    "U": "1111111111110E", "V": "11111111110A04", "W": "1111111515150A", "Y": "1111110A040404",
}.items()}


def text_rects(text, cx, y, scale, color):
    x = cx - (len(text) * 6 - 1) * scale // 2
    out = []
    for ch in text:
        for r, bits in enumerate(FONT.get(ch, [0] * 7)):
            c = 0
            while c < 5:
                n = 0
                while c + n < 5 and bits >> (4 - c - n) & 1:
                    n += 1
                if n:
                    out.append((x + c * scale, y + r * scale, n * scale, scale, color))
                c += n + 1
        x += 6 * scale
    return out


class TftDisplay:
    """Draws the 640x400 court on the 480x320 screen, sending only what changed."""

    def __init__(self, tft):
        import pong
        self.p = pong
        self.tft = tft
        self.net = [(238, y, 4, 10, GREY) for y in range(5, 320, 20)]
        self.prev = {}
        self.last_status = None

    def _layers(self, g, status):
        p = self.p
        pw, ph = p.PADDLE_WIDTH * 3 // 4, p.PADDLE_HEIGHT * 4 // 5
        score = text_rects(str(g.score_left), 180, 12, 5, WHITE) + \
            text_rects(str(g.score_right), 300, 12, 5, WHITE)
        msg = []
        if g.state == "game_over":
            msg = [(60, 110, 360, 100, WHITE), (64, 114, 352, 92, BLACK)]
            color = P1_COLOR if g.winner == "P1" else P2_COLOR
            msg += text_rects(f"{g.winner} WINS", 240, 128, 6, color)
            msg += text_rects("CLICK STICK TO RESTART", 240, 184, 2, WHITE)
        elif status.startswith("WAIT"):
            msg = [(90, 240, 300, 36, BLACK)] + text_rects("WAITING FOR OTHER BOARD", 240, 250, 2, WHITE)
        bx = max(0, min(472, g.ball_x * 3 // 4))
        by = max(0, min(312, g.ball_y * 4 // 5))
        return {
            "score": score,
            "lp": [(p.LEFT_PADDLE_X * 3 // 4, g.left_paddle_y * 4 // 5, pw, ph, P1_COLOR)],
            "rp": [(p.RIGHT_PADDLE_X * 3 // 4, g.right_paddle_y * 4 // 5, pw, ph, P2_COLOR)],
            "ball": [(bx, by, 8, 8, WHITE)],
            "msg": msg,
        }

    @staticmethod
    def _box(rects):
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        return x0, y0, max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)

    def _paint(self, box, scene):
        x0, y0, x1, y1 = box
        hits = [r for r in scene if r[0] < x1 and r[0] + r[2] > x0 and r[1] < y1 and r[1] + r[3] > y0]
        edges = sorted({y0, y1} | {e for r in hits for e in (r[1], r[1] + r[3]) if y0 < e < y1})
        out = bytearray()
        for top, bottom in zip(edges, edges[1:]):
            row = bytearray(BLACK * (x1 - x0))
            for x, y, w, h, color in hits:
                if y <= top < y + h:
                    a, b = max(x, x0) - x0, min(x + w, x1) - x0
                    row[a * 2:b * 2] = color * (b - a)
            out += row * (bottom - top)
        self.tft.blit(x0, y0, x1 - x0, y1 - y0, bytes(out))

    def render(self, game, status_text=""):
        layers = self._layers(game, status_text)
        scene = self.net + [r for rects in layers.values() for r in rects]
        if not self.prev:
            self._paint((0, 0, 480, 320), scene)
        else:
            for name, rects in layers.items():
                old = self.prev[name]
                if rects == old:
                    continue
                if name == "ball" and abs(rects[0][0] - old[0][0]) + abs(rects[0][1] - old[0][1]) > 60:
                    self._paint(self._box(old), scene)
                    self._paint(self._box(rects), scene)
                else:
                    self._paint(self._box(old + rects), scene)
        self.prev = layers
        if status_text != self.last_status:
            print(f"[{status_text}]  Q quits", flush=True)
            self.last_status = status_text

    def close(self):
        try:
            self.tft.fill(BLACK)
        finally:
            self.tft.close()


# ---------------------------- Small OLED (SSD1306, I2C) ----------------------------

class SoftI2c:
    """I2C made by switching two header pins directly, without the board's I2C hardware."""

    def __init__(self, sda, scl):
        for p in (sda, scl):
            set_function(p)
        self.sda, self.scl = Pin(sda, "high"), Pin(scl, "high")
        self.sda_dir = f"{Pin.ROOT}/gpio{HEADER[sda][1]}/direction"

    def _release_sda(self, release):
        with open(self.sda_dir, "w") as f:
            f.write("in" if release else "low")

    def ping(self, addr):
        """True if something answers at this address."""
        self._send(bytes((addr << 1,)), ack_last=False)
        self._release_sda(True)
        self.scl.set(1)
        answered = not self.sda.get()
        self.scl.set(0)
        self._release_sda(False)
        self._stop()
        return answered

    def _send(self, data, ack_last=True):
        put, d, c = os.pwrite, self.sda.fd, self.scl.fd
        put(d, b"0", 0)  # start
        put(c, b"0", 0)
        level = 0
        for i, byte in enumerate(data):
            for shift in (7, 6, 5, 4, 3, 2, 1, 0):
                bit = byte >> shift & 1
                if bit != level:
                    put(d, b"1" if bit else b"0", 0)
                    level = bit
                put(c, b"1", 0)
                put(c, b"0", 0)
            if not ack_last and i == len(data) - 1:
                return
            if level:
                put(d, b"0", 0)
                level = 0
            put(c, b"1", 0)  # the OLED's "got it" bit
            put(c, b"0", 0)

    def _stop(self):
        self.sda.set(0)
        self.scl.set(1)
        self.sda.set(1)

    def write(self, addr, data):
        self._send(bytes((addr << 1,)) + data)
        self._stop()

    def close(self):
        self.sda.close()
        self.scl.close()


class OledPanel:
    """128x64 SSD1306. Finds the OLED by itself, with SDA and SCL either way round."""

    # (pin A, function, pin B, function, Linux I2C bus, description)
    ROUTES = (
        (3, "IIC3_SDA", 5, "IIC3_SCL", 3, "SDA on pin 3, SCL on pin 5"),
        (3, "IIC4_SCL", 5, "IIC4_SDA", 4, "SCL on pin 3, SDA on pin 5"),
        (21, "IIC2_SDA", 19, "IIC2_SCL", 2, "SDA on pin 21, SCL on pin 19"),
    )
    INIT = bytes.fromhex("AED580A83FD300408D142002A1C8DA1281FFD9F1DB40A4A62E")

    def __init__(self, flip=False):
        self.fd = self.soft = None
        self.addr = 0x3C
        self.sent = None
        # The SG2000's own I2C hardware (ROUTES) never reached the OLED on our boards, so that
        # search is switched off and SoftI2c, which drives the two pins directly, is used.
        for a, fa, b, fb, bus, text in ():
            set_function(a, fa)
            set_function(b, fb)
            time.sleep(0.02)
            if self._open(bus):
                print(f"OLED found: {text}.")
                break
            set_function(a)
            set_function(b)
        else:
            self._find_soft()
        self.command(self.INIT)
        if flip:
            self.command(b"\xA0\xC0")
        self.show(bytes(1024))
        self.command(b"\xAF")

    def _find_soft(self):
        for sda, scl in ((3, 5), (5, 3)):
            soft = SoftI2c(sda, scl)
            for addr in (0x3C, 0x3D):
                if sum([soft.ping(addr) for _ in range(6)]) >= 3:
                    self.soft, self.addr = soft, addr
                    print(f"OLED found: SDA on pin {sda}, SCL on pin {scl} (direct mode).")
                    return
            soft.close()
        raise HardwareError("No OLED answered. Check VCC, GND, SDA and SCL.")

    def _write(self, data):
        if self.soft:
            self.soft.write(self.addr, data)
        else:
            os.write(self.fd, data)

    def _open(self, bus):
        try:
            fd = os.open(f"/dev/i2c-{bus}", os.O_RDWR)
        except PermissionError:
            raise HardwareError("Permission denied. Run it with sudo.") from None
        except OSError:
            return False
        for addr in (0x3C, 0x3D):
            try:
                fcntl.ioctl(fd, 0x0703, addr)
                os.write(fd, b"\x00\xE3")
                self.fd = fd
                return True
            except OSError:
                pass
        os.close(fd)
        return False

    def command(self, data):
        self._write(b"\x00" + data)

    def show(self, buf):
        """Send only the part of each 8-pixel-high strip that changed."""
        for page in range(8):
            new = buf[page * 128:page * 128 + 128]
            a, b = 0, 128
            if self.sent is not None:
                old = self.sent[page * 128:page * 128 + 128]
                if new == old:
                    continue
                while new[a] == old[a]:
                    a += 1
                while new[b - 1] == old[b - 1]:
                    b -= 1
            self.command(bytes((0xB0 | page, a & 15, 0x10 | a >> 4)))
            self._write(b"\x40" + new[a:b])
        self.sent = bytes(buf)

    def close(self):
        if self.soft:
            self.soft.close()
        else:
            os.close(self.fd)


def oled_rects(buf, rects):
    """Draw (x, y, w, h, on) boxes into a 128x64 one-bit picture."""
    for x, y, w, h, on in rects:
        for yy in range(max(0, y), min(64, y + h)):
            bit, base = 1 << (yy & 7), (yy >> 3) * 128
            for xx in range(max(0, x), min(128, x + w)):
                if on:
                    buf[base + xx] |= bit
                else:
                    buf[base + xx] &= ~bit


class OledDisplay:
    """Pong on the OLED: score on top, court below. `mirror` is also drawn (the terminal)."""

    TOP, COURT_H = 9, 55

    def __init__(self, panel, mirror=None):
        import pong
        self.p, self.panel, self.mirror = pong, panel, mirror
        self.last_status = None
        base = bytearray(1024)
        oled_rects(base, [(0, 8, 128, 1, 1)] + [(64, y, 1, 3, 1) for y in range(11, 64, 6)])
        self.base = bytes(base)
        # The OLED is drawn in the background so it can never slow the game down
        self.latest = None
        self.new_frame = threading.Event()
        self.running = True
        self.worker = threading.Thread(target=self._draw_loop, daemon=True)
        self.worker.start()

    def _draw_loop(self):
        while self.running:
            self.new_frame.wait(0.5)
            self.new_frame.clear()
            frame, self.latest = self.latest, None
            if frame is None:
                continue
            try:
                self.panel.show(frame)
            except OSError:
                # A loose wire must not stop the match. Redraw everything once it is back.
                self.panel.sent = None

    def render(self, game, status_text=""):
        p = self.p
        buf = bytearray(self.base)
        ph = p.PADDLE_HEIGHT * self.COURT_H // p.HEIGHT

        def y(v, size):
            return self.TOP + min(self.COURT_H - size, v * self.COURT_H // p.HEIGHT)

        rects = text_rects(f"P1 {game.score_left}", 30, 0, 1, 1)
        rects += text_rects(f"P2 {game.score_right}", 98, 0, 1, 1)
        rects += [(p.LEFT_PADDLE_X // 5 - 2, y(game.left_paddle_y, ph), 3, ph, 1),
                  (p.RIGHT_PADDLE_X // 5 + 1, y(game.right_paddle_y, ph), 3, ph, 1),
                  (max(0, min(125, game.ball_x // 5)), y(game.ball_y, 3), 3, 3, 1)]
        if game.state == "game_over":
            rects += [(14, 20, 100, 34, 1), (15, 21, 98, 32, 0)]
            rects += text_rects(f"{game.winner} WINS", 64, 25, 2, 1)
            rects += text_rects("CLICK STICK", 64, 43, 1, 1)
        elif status_text.startswith("WAIT"):
            rects += [(18, 28, 92, 13, 0)] + text_rects("WAITING FOR " + status_text.split()[1], 64, 31, 1, 1)
        oled_rects(buf, rects)
        self.latest = buf
        self.new_frame.set()
        if self.mirror:
            self.mirror.render(game, status_text)
        elif status_text != self.last_status:
            print(f"[{status_text}]", flush=True)
        self.last_status = status_text

    def close(self):
        self.running = False
        self.new_frame.set()
        self.worker.join(3)
        if self.mirror:
            self.mirror.close()
        try:
            self.panel.command(b"\xAE")
        except OSError:
            pass
        self.panel.close()


# ---------------------------- Joystick / buttons ----------------------------

class JoystickInput:
    """KY-023 on plain digital pins (the Oz64 header has no analog pin).

    The stick's + and GND wires go to two GPIO pins, not to the power rails. We power the
    stick one way round, then the other, and look at VRy each time. A centered stick gives
    the same answer both times. A pushed stick gives opposite answers.
    """

    SAMPLES = 5

    def __init__(self, invert=False, pins=None):
        self.quit_requested = False
        self.invert = invert
        if pins is None:
            for p in (PIN_JOY_PLUS, PIN_JOY_GND, PIN_JOY_VRY, PIN_JOY_SW):
                set_function(p)
            pins = (Pin(PIN_JOY_PLUS, "low"), Pin(PIN_JOY_GND, "low"),
                    Pin(PIN_JOY_VRY, "in"), Pin(PIN_JOY_SW, "in"))
        self.plus, self.gnd, self.vry, self.sw = pins

    def sample(self):
        """Counts over SAMPLES tries: (forward only, reverse only, click)."""
        fwd = rev = click = 0
        for _ in range(self.SAMPLES):
            self.plus.set(1)
            a, s1 = self.vry.get(), self.sw.get()
            self.plus.set(0)
            self.gnd.set(1)
            b, s2 = self.vry.get(), self.sw.get()
            self.gnd.set(0)
            fwd += a and not b
            rev += b and not a
            click += s2 and not s1
        return fwd, rev, click

    def read(self):
        fwd, rev, click = self.sample()
        need = self.SAMPLES - 1
        d = 1 if fwd >= need else -1 if rev >= need else 0
        return (-d if self.invert else d), click == self.SAMPLES

    def close(self):
        for p in (self.plus, self.gnd, self.vry, self.sw):
            p.close()


class ButtonInput:
    """Push buttons, no resistors. Each button connects its pin to the shared pin 13.

    UP = 11 to 13, DOWN = 15 to 13, RESTART = 12 to 13.
    """

    def __init__(self, pins=None):
        self.quit_requested = False
        if pins is None:
            for p in (PIN_JOY_GND, PIN_JOY_PLUS, PIN_JOY_VRY, PIN_JOY_SW):
                set_function(p)
            pins = (Pin(PIN_JOY_GND, "low"), Pin(PIN_JOY_PLUS, "in"),
                    Pin(PIN_JOY_VRY, "in"), Pin(PIN_JOY_SW, "in"))
        self.common, *self.buttons = pins

    def read(self):
        hits = [0, 0, 0]
        for _ in range(5):
            self.common.set(0)
            low = [b.get() for b in self.buttons]
            self.common.set(1)
            high = [b.get() for b in self.buttons]
            for i in range(3):
                hits[i] += high[i] and not low[i]
        up, down, restart = (h == 5 for h in hits)
        return int(down) - int(up), restart

    def close(self):
        for p in (self.common, *self.buttons):
            p.close()


# ---------------------------- Tests ----------------------------

def test_probe():
    """One spare wire on pin 22 listens while each screen signal is toggled in turn."""
    names = {16: "DC", 18: "RST", 19: "SDA", 23: "SCL/SCK", 24: "CS"}
    muxed = all([set_function(p) for p in names])
    if not muxed:
        names = {16: "DC", 18: "RST"}
        print("duo-pinmux is not installed, so only DC and RST can be checked.")
    set_function(PIN_PROBE)
    outs = {p: Pin(p, "low") for p in names}
    probe = Pin(PIN_PROBE, "in")
    print("Put one spare wire on header pin 22. Touch its other end to the breadboard row")
    print("of each screen pin, one at a time. Hold for 2 seconds. Ctrl+C when finished.\n")
    last, found = None, set()
    try:
        while True:
            heard = []
            for p, out in outs.items():
                ok = 0
                for _ in range(8):
                    out.set(1)
                    a = probe.get()
                    out.set(0)
                    ok += a and not probe.get()
                if ok == 8:
                    heard.append(p)
            if len(heard) == 1:
                text = f"OK   this row is {names[heard[0]]} (header pin {heard[0]})"
                found.add(heard[0])
            elif heard:
                text = "BAD  these are shorted together: " + ", ".join(names[p] for p in heard)
            else:
                text = None
            if text != last and text:
                print(text, flush=True)
            last = text
            time.sleep(0.1)
    except KeyboardInterrupt:
        print()
    finally:
        for p, fn in SPI_FUNCS.items():
            if p in names:
                set_function(p, fn)
        outs[PIN_RST].set(1)
    missing = [f"{names[p]} (pin {p})" for p in names if p not in found]
    print("All signals reach the breadboard." if not missing else
          "NOT heard: " + ", ".join(missing) + ". Fix or replace those wires first.")


def ask(tft, cmd, n):
    return tft.spi.transfer(bytes([cmd]) + bytes(n), hz=1_000_000)[1:]


def test_id(args):
    print("This needs one extra wire: screen SDA-O to header pin 21.\n")
    tft = Tft(**args)
    tft.dc.set(0)
    for label in ("right after start", "after 2 seconds"):
        chip, power = ask(tft, 0xD3, 4), ask(tft, 0x0A, 2)
        print(f"{label}: chip id {chip.hex(' ')}   power mode {power.hex(' ')}")
        time.sleep(2)
    if b"\x77\x96" in chip:
        print("The ST7796 chip answers.")
    elif not any(chip) or set(chip) == {255}:
        print("No answer. SDA, SCL, CS, VCC, GND or the SDA-O wire is not connected.")
    else:
        print("Unexpected answer. Send me the numbers above.")
    tft.close()


def test_screen(args):
    tft = Tft(**args)
    for name, color in (("RED", RED), ("GREEN", GREEN), ("BLUE", BLUE), ("WHITE", WHITE), ("BLACK", BLACK)):
        t = time.monotonic()
        tft.fill(color)
        print(f"{name:6} sent in {time.monotonic() - t:.2f}s", flush=True)
        time.sleep(2)
    tft.blit(10, 10, 60, 60, WHITE * 3600)
    tft.blit(410, 10, 60, 60, RED * 3600)
    tft.blit(10, 250, 60, 60, BLUE * 3600)
    print("Squares: white top-left, red top-right, blue bottom-left. Holding 10 s.")
    time.sleep(10)
    tft.close()


def test_oled(flip):
    panel = OledPanel(flip)
    panel.show(b"\xFF" * 1024)
    print("Every dot is on for 3 seconds.", flush=True)
    time.sleep(3)
    t = time.monotonic()
    buf = bytearray(1024)
    oled_rects(buf, [(0, 0, 128, 64, 1), (2, 2, 124, 60, 0)] + text_rects("PONG", 64, 14, 3, 1)
               + text_rects("SCREEN OK", 64, 46, 1, 1))
    panel.show(buf)
    print(f"It should now say PONG SCREEN OK inside a frame ({time.monotonic() - t:.2f}s to draw).", flush=True)
    time.sleep(10)
    panel.command(b"\xAE")
    panel.close()


def test_joystick(invert):
    stick = JoystickInput(invert)
    print("Move the stick up, down, and click it. Ctrl+C to stop.")
    try:
        while True:
            raw = stick.sample()
            d, click = stick.read()
            word = {-1: "UP", 0: "center", 1: "DOWN"}[d]
            print(f"\r{word:7}{'CLICK' if click else '':6} raw={raw}   ", end="", flush=True)
            time.sleep(0.1)
    except KeyboardInterrupt:
        print()
    stick.close()


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("test", choices=["probe", "id", "screen", "oled", "joystick"])
    ap.add_argument("--spi-hz", type=int, default=8_000_000)
    ap.add_argument("--spi-mode", type=int, choices=[0, 3], default=0)
    ap.add_argument("--no-invert", action="store_true", help="use if colors look like a negative")
    ap.add_argument("--flip", action="store_true", help="turn the picture upside down")
    ap.add_argument("--joy-invert", action="store_true")
    a = ap.parse_args()
    screen = dict(hz=a.spi_hz, mode=a.spi_mode, invert=not a.no_invert, flip=a.flip)
    try:
        {"probe": test_probe, "id": lambda: test_id(screen), "screen": lambda: test_screen(screen),
         "oled": lambda: test_oled(a.flip), "joystick": lambda: test_joystick(a.joy_invert)}[a.test]()
    except HardwareError as e:
        sys.exit(f"ERROR: {e}")


if __name__ == "__main__":
    main()
