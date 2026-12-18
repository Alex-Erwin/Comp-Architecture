# Two-Board Multiplayer Pong

**Computer Architecture final project by Fisher, Dylan, and Alex**

Two-player Pong on two PINE64 Oz64 boards. Each player has their own board, joystick and OLED screen. The boards are joined by a single Ethernet cable and play the same match. The game starts by itself when the boards get power, with no Wi-Fi, router or laptop.

## Status: complete and working

Tested on the real hardware on December 18, 2026:

| Feature | Status |
| --- | --- |
| Pong rules: paddles, bounces, scoring, first to 5 wins, restart | Working |
| Live match between two boards over a direct Ethernet cable | Working |
| KY-023 joystick on each board | Working |
| 0.96 inch OLED screen on each board | Working |
| Automatic start at power-on | Working |
| Playing over SSH with a keyboard and text display | Working (used as a backup) |
| 3.5 inch color screen (ST7796) | Not working, replaced by the OLEDs |

**Known limits**

- The OLEDs are small, so the game is hard to see from far away.
- If an OLED wire comes loose during a match, that board has to be restarted to bring the picture back.
- The optional buzzer and 1602 LCD scoreboard were not added.

See [STATUS.md](STATUS.md) for the problems we ran into and [DESIGN.md](DESIGN.md) for how it works.

## How to play

1. Connect the two boards with an Ethernet cable.
2. Plug in both power supplies and wait up to two minutes.
3. Push the joystick up or down to move your paddle. Board 1 is on the left and Board 2 is on the right.
4. The first player to 5 points wins. Click a joystick to start a new match.

If one board starts first, it shows a waiting message until the other one joins.

## Hardware

For each board: one PINE64 Oz64 (Sophgo SG2000) running Debian, one KY-023 joystick, one 0.96 inch 128x64 SSD1306 I2C OLED, a breadboard and jumper wires. The pair also needs one Ethernet cable.

Both boards are wired the same way. Pin numbers are positions on the 26-pin header.

| Part | Label | Header pin |
| --- | --- | --- |
| OLED | VCC | 1 (3.3 V) |
| OLED | SDA | 3 |
| OLED | SCL | 5 |
| OLED | GND | 6 |
| Joystick | +5V | 11 |
| Joystick | SW | 12 |
| Joystick | GND | 13 |
| Joystick | VRy | 15 |

The joystick's +5V and GND go to GPIO pins 11 and 13, **not** to the power pins. [DESIGN.md](DESIGN.md) explains why. Header pins 2 and 4 carry 5 V and must stay empty.

## Installing

Give Board 1 the address `192.168.10.1` and Board 2 the address `192.168.10.2` on `end0`. Copy this folder to `~/pong2` on each board, then run this on each one:

```bash
bash ~/pong2/pong_autostart.sh host     # Board 1
bash ~/pong2/pong_autostart.sh client   # Board 2
```

To turn automatic start off: `bash ~/pong2/pong_autostart.sh off`

The code uses only the Python standard library, plus the `duo-pinmux` tool that comes with the board's Debian image.

### Running it by hand

```bash
cd ~/pong2
sudo bash start.sh host   --display oled --input joystick   # Board 1
sudo bash start.sh client --display oled --input joystick   # Board 2
sudo bash start.sh solo                                     # one board against the computer
```

Without the options, the game uses the terminal and keyboard: W and S move, R restarts, Q quits.

### Testing the parts

```bash
python3 pong.py                     # game rules self-test, runs on any computer
sudo python3 oz64_hw.py oled        # test the screen
sudo python3 oz64_hw.py joystick    # shows UP, DOWN and CLICK
```

## Files

| File | Purpose |
| --- | --- |
| `pong.py` | Game rules and physics, with no hardware code |
| `run_pong.py` | Main program: input, network and display loop |
| `oz64_hw.py` | Oz64 pins, joystick, OLED and color screen drivers, and hardware tests |
| `start.sh` | Starts a match by hand |
| `pong_autostart.sh` | Sets up automatic start at power-on |


 ## Tools used

We used Claude on this project.

- Claude Helped write `oz64_hw.py`, `start.sh` and `pong_autostart.sh`, made the final changes to `run_pong.py`,. It also helped us find and fix problems using the test results and photos we sent it.
- The original `pong.py` and `run_pong.py` were written by Alex.
- Claude also helped make the image that we used for this board.

We wired the hardware and ran every test on the boards ourselves.
