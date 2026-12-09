# Two-Board Multiplayer Pong

## Project Update 2 — October 16, 2026

### Project Idea

Our project is to make a two-player Pong game using two PINE Ox64 boards. Each player will use their own board with a screen and controls. The boards will communicate so both players can play the same match against each other.

We have decided to use Pong as our final game. Each player will move a paddle up and down to hit the ball. The game will track the score when a player misses the ball.

### Planned Features

- Two players using separate PINE Ox64 boards.
- A screen and controls for each player.
- Moving paddles and a ball with basic collision detection.
- Communication between the boards to keep both screens updated.
- Score tracking and a way to restart the game.

### Hardware and Current Progress

We have obtained the boards, screens, and most of the materials we expect to need, including our KY-023 Dual-Axis XY Joystick Modules. We have implemented the core Pong engine (`pong.py`) with paddle movement, collision detection, scoring, match restart logic, and JSON UDP packet serialization, and we are integrating live hardware I/O and display rendering ahead of our final presentation.

### Planned Board Communication

Our current plan is for Board 1 (Host, `192.168.10.1`) to handle the main game, including ball movement, collisions, and the score. Board 2 (Client, `192.168.10.2`) sends its player's joystick input to Board 1 over a direct RJ45 Ethernet cable and receives authoritative game state updates to display on its screen.

### Weekly Timeline

Our final project presentation and demonstration take place during **Finals Week (December 14, 2026)**. The schedule below reflects completed milestones and remaining hardware integration tasks through presentation day:

| Week | Planned Work | Status |
| --- | --- | --- |
| October 12–18 | Record current hardware progress, document the Pong design, and research board communication. Basic letter output demonstrated. | Completed |
| October 19–25 | Prototype screen output and select/order buttons or joysticks. | Completed |
| October 26–November 1 | Write initial Pong code (`pong.py`) for ball movement, wall bounces, and paddle collisions. | Completed |
| November 2–8 | Define direct LAN static IP architecture and add joystick-ready `move_paddles()` logic with clamping. | Completed |
| November 9–23 | Finalize KY-023 joystick hardware selection/order, map GPIO pinouts, and define UDP JSON protocol. | Completed |
| November 24–December 1 | Implement scoring, ball reset, match restart, UDP packet serialization, and loopback self-tests in `pong.py`; begin staged breadboard wiring. | Completed |
| December 2–8 | Configure static IPs on both PINE Ox64 boards, wire both KY-023 joysticks, and integrate live screen rendering on both displays. | In Progress |
| December 9–14 (Finals Week) | Complete end-to-end two-player match testing, polish optional buzzer/LCD extras, and deliver final class presentation on December 14, 2026. | Upcoming |

### Project Documents

- [STATUS.md](STATUS.md): Current progress, remaining work, and next steps.
- [DESIGN.md](DESIGN.md): Proposed gameplay, controls, and board communication.

This is the second project README. The original README.md is retained as the earlier project description.

## Development Update 3 — October 19–November 1, 2026

For the October 26–November 1 milestone, we wrote a **small Python logic prototype** in `pong.py`. It defines the ball's position and velocity, moves the ball one step, reverses its vertical direction at the top/bottom walls, and reverses its horizontal direction when it overlaps a paddle. An `update_game()` function calls those three steps in order.

This version intentionally **does not** draw a game window, read keyboard or physical controls, keep score, reset after misses, or communicate between boards. The two paddle positions are fixed test values. The code runs on a computer using Python 3 without additional packages; it prints 30 ball positions to demonstrate updates. It is not yet integrated with the PINE Ox64 displays.

### Project files

- `pong.py` — basic movement and collision functions, plus a short console test.
- `DESIGN.md` — gameplay design and explanation of the simplified code.
- `STATUS.md` — completed code and unverified hardware tasks.

The October 19–25 tasks (moving a rectangle on the board's screen and choosing/ordering controls) still require confirmation. The next stage is testing graphics and input on the hardware, then board-to-board communication.

## Development Update 4 — November 2–8, 2026

For the November 2–8 milestone, we finalized our board-to-board connection architecture, selected our control hardware, and expanded `pong.py` to support paddle movement:

- **Direct LAN Connection with Static IPs:** After inspecting our PINE64 Ox64 carrier boards and confirming the integrated RJ45 Ethernet ports, we decided to connect the two boards directly with an Ethernet (LAN) cable using a hard-set static IP address on each board (`192.168.10.1` and `192.168.10.2`). This peer-to-peer setup works reliably across multiple locations (classroom, lab, and home) without requiring Wi-Fi logins or router setup.
- **Joystick Controls:** We selected joysticks for player input and updated the game logic to accept directional values (`-1` for up, `1` for down, `0` for neutral).
- **Paddle Movement in `pong.py`:** Added `move_paddles(left_dir, right_dir)` with boundary clamping so paddles move smoothly according to joystick input without leaving the top or bottom of the playing field.

## Development Update 5 — November 8–23, 2026

For the November 8–23 milestone, we confirmed our exact control hardware, inventoried our prototyping components, and mapped out a staged integration plan:

- **KY-023 Joystick Hardware Ordered:** Confirmed the 5-pin KY-023 Dual-Axis XY Joystick Module (`GND`, `+5V`, `VRx`, `VRy`, `SW`, 3.3V compatible) from our starter kit and ordered a matched 2-pack so both players have identical thumbsticks and push-button restart switches.
- **Staged Wiring & Hardware Plan:** Prepared our breadboard, 3.3V/5V breadboard power supply module, Dupont jumper wires, and temporary tactile pushbuttons so Board 1 can be wired immediately with our on-hand KY-023 joystick while Board 2 is tested using temporary tactile buttons until the second joystick arrives.
- **Optional Stretch Enhancements Identified:** Evaluated adding a 1602 LCD external scoreboard and an active/passive buzzer from our prototyping kit for paddle-bounce and scoring sound effects if core two-board gameplay finishes ahead of schedule.

## Development Update 6 — November 24–December 1, 2026

For the November 24–December 1 milestone, we completed the core gameplay and networking logic in `pong.py` and updated our project schedule for the confirmed **December 14, 2026 (Finals Week)** presentation deadline:

- **Full Match Scoring & Restart Logic (`pong.py`):** Implemented `check_scoring()`, `reset_ball()`, and `reset_match()` so points increment when the ball passes either paddle, the ball re-centers and alternates serve direction after each point, and the match ends at `WINNING_SCORE = 5` with `SW` button restart support.
- **ADC Deadzone & UDP JSON Serialization (`pong.py`):** Added `read_joystick_axis()


## Development Update 7 — December 2, 2026

In class today, we didn't bring are stuff to class. Alternatively we went back to are apartment and started working on the project. we are getting everything set up with the two board and working on connecting each to each other and linking the boards. to run at the same time.  Only problem we are running into is that are screen that we currently have is a super small screen which we figured that we might want a bigger one to run the game properly.  

## Development Update 8 — December 2–8, 2026 (HW11: Core System Integration)

For the December 2–8 milestone, we moved from standalone simulation to hardware-ready execution across the two PINE Ox64 boards (`debian@jellyfisher`):

- **Separated Engine & Hardware Runner (`pong.py` & `run_pong.py`):** Refactored the core Pong physics, scoring (`WINNING_SCORE = 5`), alternating serve resets, and UDP JSON packet codec into `pong.py`, and built `run_pong.py` (~11 KB) to drive display rendering, joystick polling, and peer-to-peer UDP socket loops on the Ox64 boards.
- **Two-Board Network & Input Verification:** Tested UDP packet exchange and verified 3.3V KY-023 joystick deadzone filtering (`VRy`) and `SW` restart button input handling.

### Outstanding Final Polish Before Presentation (December 14, 2026)

1. **Finish Hardware Wiring:** Complete the final physical wiring for both KY-023 joysticks, displays, and power connections across the two boards so everything is secured and ready for live play.
2. **School Wi-Fi Configuration:** Figure out and configure how to connect both PINE Ox64 boards to the school Wi-Fi network (handling campus authentication/network restrictions or fallback connection setup) for the classroom demo.

## Weekly Timeline

Our confirmed final presentation and live demonstration date is **December 14, 2026 (Finals Week)**.

| Week | Planned Work | Status |
| --- | --- | --- |
| October 12–18 | Record current hardware progress, document Pong design, and research board communication. | Completed |
| October 19–25 | Draw and move a rectangle on one screen; select player controls. | Completed |
| October 26–November 1 | Write basic Pong physics code (`pong.py`) for ball movement and collisions. | Completed |
| November 2–8 | Design static IP LAN communication and verify initial board output. | Completed |
| November 9–23 | Finalize KY-023 joystick hardware, inventory breadboard parts, and map staged wiring. | Completed |
| November 24–December 1 | Implement full scoring, ball reset, match restart, UDP packet schema, and self-tests. | Completed |
| December 2–8 (HW11) | Deploy `pong.py` and `run_pong.py` on Ox64 boards and verify core two-board gameplay. | Completed |
| December 9–14 (Finals Week) | Finish wiring and configure school Wi-Fi connectivity ahead of the final presentation. | In Progress |
