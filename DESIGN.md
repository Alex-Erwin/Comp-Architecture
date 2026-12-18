# Design

## Overview

```
 Joystick 1        OLED 1                        Joystick 2        OLED 2
     |                ^                              |                ^
     v                |                              v                |
 +--------------------------+                    +--------------------------+
 | Board 1, host            |   joystick moves   | Board 2, client          |
 | 192.168.10.1             | <----------------- | 192.168.10.2             |
 | runs the game            | -----------------> | shows the game           |
 +--------------------------+    game state      +--------------------------+
                         direct Ethernet cable, UDP port 5005
```

Only Board 1 runs the game rules. Board 2 sends its joystick moves and draws whatever Board 1 sends back. With one board in charge, the two screens cannot disagree about the score or the ball.

## Game rules (`pong.py`)

The court is 640 by 400 units, and each display scales it to its own size. `PongGame.step()` advances the game by one frame. It moves the paddles and ball, checks for bounces and points, and ends the match at 5. The bounce angle depends on where the ball hits the paddle. After each point there is a short pause before the next serve.

This file has no hardware code, so it can be tested on any computer.

## Network

Both boards send one small JSON message over UDP per frame, with a target of 30 frames per second.

| Direction | Fields |
| --- | --- |
| Board 2 to Board 1 | `dir` (-1 up, 0 still, 1 down), `btn` (1 if the stick is clicked) |
| Board 1 to Board 2 | `bx`, `by` (ball), `lp`, `rp` (paddles), `sl`, `sr` (scores), `st` (state), `wn` (winner) |

We chose UDP because a lost message does not matter: each game state message holds the whole state, and the next one arrives right away. If Board 1 hears nothing for two seconds, it pauses the match and continues when Board 2 returns.

## Joystick without an analog pin

A KY-023 joystick normally needs an analog input, which the Oz64's 26-pin header does not have. We connect the stick's two power pins to GPIO pins so that the program can power it in either direction:

1. Power it forwards and read VRy as on or off.
2. Power it backwards and read VRy again.

With the stick centered, VRy is at half voltage both times, so the two readings match. With the stick pushed, the two readings are opposite, and which one is on gives the direction. The program repeats this five times per frame and ignores unclear results. The click switch is read in the same cycle.

This gives up, down or center, which is all Pong needs.

## OLED

The OLED uses I2C. The board's I2C hardware did not reach it, so `SoftI2c` in `oz64_hw.py` creates the signals by switching header pins 3 and 5 directly. This is slower, so two things keep the game smooth:

- Only the parts of the picture that changed are sent.
- Drawing runs in a separate thread, so the game does not wait for the screen.

## Automatic start

`pong_autostart.sh` installs a systemd service called `pong2` that starts the game at power-on and restarts it if it stops. With no router connected, the normal network setup can remove the board's address, so the service checks every two seconds and puts it back.
