# Two-Board Pong Design

## Initial Design — October 16, 2026

This document describes our proposed design. So far, we have successfully displayed letters on a screen connected to one board and built out the core game engine in `pong.py`.

### Gameplay

Each player controls one paddle that moves up and down. A ball moves across the screen and bounces off the top and bottom edges and the paddles. If the ball passes a paddle, the other player receives a point. After each point, the ball resets to the center for the next serve.

Both screens show the same playing field and score. Pressing the joystick thumbstick switch (`SW`) resets the match once a player reaches `WINNING_SCORE = 5`.

### Hardware Setup

- Two PINE64 Ox64 boards with carrier boards (onboard 10/100 RJ45 Ethernet, 26-pin GPIO header, MIPI LCD interface).
- A screen connected to each board.
- One KY-023 Dual-Axis XY Joystick Module per player (`GND`, `+5V` powered at 3.3V, `VRy`, `SW`).
- Direct point-to-point RJ45 Ethernet patch cable connecting the two boards.

### Controls

Each player uses a KY-023 thumbstick's vertical axis (`VRy`) mapped to `-1` (up), `0` (neutral deadzone), or `1` (down), plus the integrated `SW` push-button to trigger match restarts.

### Responsibilities of Each Board

| Board | Planned Responsibilities |
| --- | --- |
| Board 1: Main game board (`192.168.10.1`) | Read Player 1's joystick, receive Player 2's UDP input packet, run `update_game()`, check collisions and scoring, draw the game, and send authoritative JSON state packets to Board 2. |
| Board 2: Second player board (`192.168.10.2`) | Read Player 2's joystick, transmit input packets to Board 1 over UDP port `5005`, receive the authoritative game state, and render it on its screen. |

Using one board as the authoritative simulation host prevents desynchronization between the two displays.

## Development Update — October 19–November 1, 2026

### Initial Python Prototype (`pong.py`)

The first gameplay implementation established a 640-by-400 coordinate system, a 10-by-10 ball starting at `(320, 200)` with velocity `(4, 3)`, and two 12-by-80 paddles:

- `move_ball()` adds `ball_dx` and `ball_dy` to the ball coordinates.
- `wall_collision()` checks top and bottom boundaries and reverses vertical movement.
- `paddle_collision()` checks whether the ball overlaps a paddle while moving toward it and reverses horizontal movement.
- `update_game()` runs each simulation step in sequence.

## Development Update — November 2–8, 2026

### Network Architecture and Paddle Movement

- **Direct Ethernet Link:** Confirmed onboard RJ45 ports on both PINE64 Ox64 carrier boards and selected a direct static-IP Ethernet link (`192.168.10.1` and `192.168.10.2`) for router-free operation.
- **Input-Driven Paddles:** Added `move_paddles(left_dir, right_dir)` with screen-edge clamping (`0` to `HEIGHT - PADDLE_HEIGHT`).

## Development Update — November 8–23, 2026

### Controller Hardware & Staged Wiring Architecture

- **KY-023 Joystick Interface:** Standardized on 5-pin KY-023 modules powered at **3.3V** so `VRy` stays safely within Ox64 ADC voltage limits.
- **Optional Peripherals:** Documented optional 5V 1602 LCD scoreboard (4-bit parallel GPIO mode) and buzzer sound cues (`last_event` triggers) if time permits before presentation day.

## Development Update — November 24–December 1, 2026

### Complete Match State Machine & UDP Packet Specification (`pong.py`)

We expanded `pong.py` from a movement/collision prototype into a complete stateful game engine with network serialization:

- **Scoring & Match Lifecycle:**
  - `check_scoring()` increments `left_score` when `ball_x > WIDTH` and `right_score` when `ball_x + BALL_SIZE < 0`.
  - `reset_ball(serve_direction)` re-centers the ball at `(315, 195)` after each point and launches toward the player who was scored on.
  - Reaching `WINNING_SCORE = 5` sets `game_over = True` and records `winner`; `reset_match()` clears scores and resumes play when `restart_pressed=True` (`SW` button).
- **ADC Deadzone Filtering:** `read_joystick_axis(adc_value, center=2048, deadzone=300)` prevents paddle drift when the KY-023 thumbstick is at rest.
- **Authoritative UDP JSON Schema (Port `5005`):**
  - **Client -> Host (`encode_input_packet`):** `{"dir": -1|0|1, "restart": bool}`
  - **Host -> Client (`encode_state_packet`):** `{"ball_x": int, "ball_y": int, "left_paddle_y": int, "right_paddle_y": int, "left_score": int, "right_score": int, "game_over": bool, "winner": str|null, "event": str|null}`
  - The `event` field (`"paddle_hit"`, `"wall_hit"`, `"score_left"`, `"score_right"`, `"game_over"`) provides clean hooks for optional buzzer sound effects during hardware integration.
 
    ## Development Update — December 2–8, 2026

### Split Runtime Architecture (`pong.py` vs. `run_pong.py`)

To keep game rules testable off-hardware while running efficiently on the PINE Ox64 boards, the software is split into two modules in `~/pong/`:

1. **`pong.py` (Pure Game & Protocol Engine):** Manages field dimensions, ball/paddle kinematics, collision detection, scoring (`WINNING_SCORE = 5`), JSON UDP packet encoding/decoding (`port 5005`), and headless unit self-tests.
2. **`run_pong.py` (Ox64 Hardware & Display Runner):** Handles non-blocking UDP socket polling between Board 1 (host/authoritative state) and Board 2 (client paddle input/state mirror), reads 3.3V KY-023 joystick axes/buttons, and renders the live frame buffer to each board's display.
