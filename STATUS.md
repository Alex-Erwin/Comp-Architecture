# Project Status

**Final status, December 18, 2026: complete.** Two Oz64 boards play a live match over one Ethernet cable, each with its own joystick and OLED, and start by themselves at power-on.

## What we tested on the hardware

- The two boards link and play a full match, first through a router and then over a direct cable.
- Both joysticks move the correct paddle in the correct direction.
- Both OLEDs show the live game.
- With only power and the direct cable connected, both boards start the game and link by themselves.

## Corrections to earlier updates

Some of our earlier updates were wrong or described plans as finished work:

- The boards are **Oz64**, not Ox64.
- We reported that the joystick's analog readings were calibrated and verified. They were not. The Oz64's 26-pin header has no analog input, so that approach could not work, and we replaced it.
- We reported the two-board match as verified in early December. It first worked on real hardware on the night of December 17 to 18.
- Some function names and the network packet format in the older documents did not match the code. [DESIGN.md](DESIGN.md) now describes the real ones.

## Problems we solved

| Problem | What we did |
| --- | --- |
| The header has no analog pin for the joystick | Read the stick with digital pins by powering it in both directions and comparing the results |
| The Linux GPIO numbers do not match the header pin numbers | Worked out the mapping from the Oz64 schematic and the matching Milk-V Duo S pin table |
| The OLED did not answer through the board's I2C hardware | Wrote a small I2C driver that switches the two pins directly |
| The OLED ignored the first request every time | Ask several times before deciding that no screen is connected |
| The network setup could remove the board's address with no router present | The start-up script keeps putting the address back |

## What did not work

**3.5 inch ST7796 color screen.** It flashed white and then went dark. Our first driver used the wrong GPIO lines for the DC and RST signals. Correcting them did not fix it. The solder joints on the screen's pins look poor, and the flash matches what we would expect if the DC signal were not reaching the screen, so we think that is the cause. We did not confirm it, because the screen was borrowed and we did not want to resolder it. The driver is still in `oz64_hw.py`.

## Possible next steps

- Fix the solder joints and try the color screen again.
- Add the buzzer. `run_pong.py` already has code for it, but we have not tested it.
- Speed the ball up during long rallies.
