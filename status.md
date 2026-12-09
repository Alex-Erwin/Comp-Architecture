# Project Status

## Current Status (As of December 1, 2026)

- **Core Game & Network Engine (`pong.py`):** Completed and verified via automated self-tests (`run_self_tests()`), including paddle movement with boundary clamping, ball movement, wall/paddle collisions, score tracking (`WINNING_SCORE = 5`), ball reset after misses, match restart, 12-bit ADC deadzone mapping, and JSON UDP packet serialization over loopback sockets.
- **Control Hardware:** KY-023 Dual-Axis XY Joystick Modules selected and ordered (1 unit on hand for Board 1 wiring; matched 2-pack arriving for dual-joystick play).
- **Board-to-Board Networking:** Direct RJ45 Ethernet peer-to-peer architecture (`192.168.10.1` Host, `192.168.10.2` Client, UDP port `5005`) designed and packet-tested; physical static IP configuration on the two PINE Ox64 boards is next.
- **Display Output:** Basic character output confirmed earlier on one Ox64 screen; full Pong frame rendering on both screens is in progress for the December 14, 2026 final demonstration.

## Update 3: October 19–November 1, 2026

### Code prepared

- Created a simplified `pong.py` with `move_ball()`, `wall_collision()`, `paddle_collision()`, and `update_game()`.
- Defined the playing field, ball velocity and size, and fixed test paddle positions.
- Added a small console demonstration that prints ball coordinates for 30 updates.
- Removed desktop graphics, keyboard controls, and game features outside this milestone's basic movement/collision scope.

## Update 4: November 2–8, 2026

### Decisions and Code Progress

- **Direct LAN with Static IPs:** Confirmed RJ45 Ethernet ports on both PINE64 Ox64 carrier boards and chose a direct point-to-point Ethernet cable with hard-set static IP addresses so the game runs reliably without Wi-Fi or router configuration.
- **Controller Selection:** Chose joysticks for player input (`-1` up, `0` neutral, `1` down).
- **Paddle Movement Added (`pong.py`):** Implemented `move_paddles(left_dir, right_dir)` with boundary clamping and updated `update_game()` so paddle movement executes prior to ball updates and collision checks.

## Update 5: November 8–23, 2026

### Hardware Inventory & Procurement

- **KY-023 Joystick Ordered:** Identified the exact 5-pin KY-023 Dual-Axis XY Joystick Module (`GND`, `+5V`, `VRx`, `VRy`, `SW`) from our starter kit and ordered a matched 2-pack so both boards use identical 3.3V-compatible controllers with built-in push-button restart switches.
- **Prototyping Parts Verified:** Confirmed availability of breadboard, 3.3V/5V breadboard power supply module, Dupont jumper wires, tactile pushbuttons (for temporary Player 2 controls during initial testing), 1602 LCD module, and buzzers.

## Update 6: November 24–December 1, 2026

### Code & Verification Milestones

- **Scoring, Reset & Match Restart (`pong.py`):** Added `check_scoring()`, `reset_ball()`, and `reset_match()` to handle point detection (`left_score`, `right_score`), alternating serves, win detection (`WINNING_SCORE = 5`), and `SW` push-button match resets.
- **Joystick Mapping & UDP Loopback Tests (`pong.py`):** Implemented `read_joystick_axis()` with configurable center deadzone, JSON UDP packet helpers (`encode_input_packet()`, `decode_input_packet()`, `encode_state_packet()`), and `run_self_tests()` verifying clamping, scoring, win/restart state transitions, and live loopback UDP packet exchange.
- **Timeline Updated for Finals Week:** Confirmed **December 14, 2026** as the final project presentation date and updated `README.md` milestones accordingly.

### Verification Status

| Item | Status |
| --- | --- |
| Carrier board Ethernet hardware check | Confirmed (RJ45 port present on both carrier boards) |
| Direct LAN and static IP architecture | Packet format & loopback UDP verified; physical Ox64 static IP setup next |
| Player control selection & ADC mapping | KY-023 joysticks selected/ordered; `read_joystick_axis()` verified in code |
| Full Pong engine (`pong.py` movement, collision, scoring, reset) | Written and verified via `run_self_tests()` |
| Moving graphics on PINE Ox64 screen | Initial text verified; full Pong frame drawing in progress |
| Live physical Ethernet packet transmission between boards | Scheduled for December 2–8 hardware integration session |

### Next Steps

1. Set static IPs (`192.168.10.1` and `192.168.10.2`) on both PINE Ox64 boards and verify `ping` and UDP packet exchange over the Ethernet cable.
2. Wire the KY-023 joysticks to the 26-pin GPIO/ADC headers (3.3V power, `VRy` analog input, `SW` digital restart pin).
3. Connect `update_game()` and `get_state_packet()` to the Ox64 screen drawing loop on both boards.
4. Run full two-player match tests ahead of the **December 14, 2026** final presentation.

## Update 7: December 2–8, 2026 (HW11 Milestone)

### Accomplishments This Week

- **Deployed `run_pong.py` Hardware Runner:** Created `run_pong.py` (~11 KB) on the PINE Ox64 (`~/pong/`) to bind the core `pong.py` state engine to live hardware inputs, UDP socket I/O, and display output.
- **Completed Core Gameplay & Networking Loop:** Verified full end-to-end match flow—including paddle clamping, ball bounces, left/right point scoring, alternating serves, game-over detection at 5 points, and physical `SW` button match restarts over UDP port `5005`.
- **Hardware Input Calibration:** Verified 3.3V KY-023 `VRy` analog readings with center deadzone filtering (`-1`, `0`, `1`) and clean digital debouncing on the `SW` switch.

### Verification Status

| Item | Status |
| --- | --- |
| Carrier board Ethernet hardware & static IP LAN | Confirmed and tested via UDP loopback/peer packets |
| KY-023 joystick (`VRy` + `SW`) 3.3V wiring & deadzone | Verified (`-1`, `0`, `1` mapping and restart trigger) |
| Core game engine (`pong.py` — scoring, reset, win state) | Complete and verified via automated self-tests |
| Hardware execution & rendering runner (`run_pong.py`) | Implemented and deployed on PINE Ox64 (`~/pong/`) |
| Live two-board synchronized rally stress-test | Working; minor frame-pacing polish queued for finals |
| Optional 1602 LCD scoreboard & active buzzer | Wiring mapped; queued as final polish if time permits |

### Next Steps (December 9–14)

1. Run extended two-player matches to fine-tune UDP tick rate and display refresh smoothness.
2. Secure breadboard and joystick wiring for transport to the December 11 presentation.
3. Optionally attach the 1602 LCD scoreboard and active buzzer on Board 1, then record a backup demo video.
