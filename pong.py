"""Core Pong game engine (640x400 logical court, hardware-independent)."""

WIDTH = 640
HEIGHT = 400
BALL_SIZE = 10
PADDLE_WIDTH = 12
PADDLE_HEIGHT = 80
PADDLE_SPEED = 8
LEFT_PADDLE_X = 20
RIGHT_PADDLE_X = WIDTH - 20 - PADDLE_WIDTH
WINNING_SCORE = 5
SERVE_PAUSE_FRAMES = 20


class PongGame:
    def __init__(self, winning_score=WINNING_SCORE):
        self.winning_score = winning_score
        self.reset_match()

    def reset_match(self):
        self.score_left = 0
        self.score_right = 0
        self.left_paddle_y = (HEIGHT - PADDLE_HEIGHT) // 2
        self.right_paddle_y = (HEIGHT - PADDLE_HEIGHT) // 2
        self.state = "playing"  # "playing" | "paused" | "game_over"
        self.winner = ""
        self._serve_dir = 1
        self.reset_ball(serve_to=self._serve_dir)

    def reset_ball(self, serve_to=1):
        self.ball_x = (WIDTH - BALL_SIZE) // 2
        self.ball_y = (HEIGHT - BALL_SIZE) // 2
        self.ball_dx = 6 * (1 if serve_to >= 0 else -1)
        self.ball_dy = 3
        self.serve_pause = SERVE_PAUSE_FRAMES

    def move_paddles(self, left_dir=0, right_dir=0):
        """Move paddles vertically (-1 up, 1 down, 0 neutral) and clamp to court."""
        self.left_paddle_y += int(left_dir) * PADDLE_SPEED
        self.right_paddle_y += int(right_dir) * PADDLE_SPEED

        max_y = HEIGHT - PADDLE_HEIGHT
        self.left_paddle_y = max(0, min(max_y, self.left_paddle_y))
        self.right_paddle_y = max(0, min(max_y, self.right_paddle_y))

    def step(self, left_dir=0, right_dir=0, restart=False):
        """Advance one frame. Returns a list of event names for audio/UI hooks."""
        events = []

        if self.state == "game_over":
            if restart:
                self.reset_match()
                events.append("restart")
            return events

        if self.state == "paused":
            return events

        self.move_paddles(left_dir, right_dir)

        if self.serve_pause > 0:
            self.serve_pause -= 1
            return events

        # Move ball
        self.ball_x += self.ball_dx
        self.ball_y += self.ball_dy

        # Top / bottom wall bounce
        if self.ball_y <= 0:
            self.ball_y = 0
            self.ball_dy = abs(self.ball_dy)
            events.append("wall_hit")
        elif self.ball_y + BALL_SIZE >= HEIGHT:
            self.ball_y = HEIGHT - BALL_SIZE
            self.ball_dy = -abs(self.ball_dy)
            events.append("wall_hit")

        # Left paddle collision
        if (
            self.ball_dx < 0
            and LEFT_PADDLE_X <= self.ball_x <= LEFT_PADDLE_X + PADDLE_WIDTH
            and self.ball_y + BALL_SIZE >= self.left_paddle_y
            and self.ball_y <= self.left_paddle_y + PADDLE_HEIGHT
        ):
            self.ball_x = LEFT_PADDLE_X + PADDLE_WIDTH
            self.ball_dx = abs(self.ball_dx)
            offset = (self.ball_y + BALL_SIZE / 2) - (self.left_paddle_y + PADDLE_HEIGHT / 2)
            self.ball_dy = max(-7, min(7, int(round(offset / 7)))) or 2
            events.append("paddle_hit")

        # Right paddle collision
        elif (
            self.ball_dx > 0
            and RIGHT_PADDLE_X - BALL_SIZE <= self.ball_x <= RIGHT_PADDLE_X
            and self.ball_y + BALL_SIZE >= self.right_paddle_y
            and self.ball_y <= self.right_paddle_y + PADDLE_HEIGHT
        ):
            self.ball_x = RIGHT_PADDLE_X - BALL_SIZE
            self.ball_dx = -abs(self.ball_dx)
            offset = (self.ball_y + BALL_SIZE / 2) - (self.right_paddle_y + PADDLE_HEIGHT / 2)
            self.ball_dy = max(-7, min(7, int(round(offset / 7)))) or -2
            events.append("paddle_hit")

        # Scoring
        if self.ball_x + BALL_SIZE < 0:
            self.score_right += 1
            events.append("score_right")
            if self.score_right >= self.winning_score:
                self.state = "game_over"
                self.winner = "P2"
                events.append("game_over")
            else:
                self._serve_dir = -1
                self.reset_ball(serve_to=self._serve_dir)

        elif self.ball_x > WIDTH:
            self.score_left += 1
            events.append("score_left")
            if self.score_left >= self.winning_score:
                self.state = "game_over"
                self.winner = "P1"
                events.append("game_over")
            else:
                self._serve_dir = 1
                self.reset_ball(serve_to=self._serve_dir)

        return events

    def to_state_dict(self):
        return {
            "bx": int(self.ball_x),
            "by": int(self.ball_y),
            "lp": int(self.left_paddle_y),
            "rp": int(self.right_paddle_y),
            "sl": self.score_left,
            "sr": self.score_right,
            "st": self.state,
            "wn": self.winner,
        }

    def apply_state_dict(self, data):
        self.ball_x = int(data.get("bx", self.ball_x))
        self.ball_y = int(data.get("by", self.ball_y))
        self.left_paddle_y = int(data.get("lp", self.left_paddle_y))
        self.right_paddle_y = int(data.get("rp", self.right_paddle_y))
        self.score_left = int(data.get("sl", self.score_left))
        self.score_right = int(data.get("sr", self.score_right))
        self.state = str(data.get("st", self.state))
        self.winner = str(data.get("wn", self.winner))


if __name__ == "__main__":
    game = PongGame()
    game.serve_pause = 0
    for frame in range(120):
        ev = game.step(left_dir=-1 if frame < 15 else 1, right_dir=1 if frame < 15 else -1)
        if ev:
            print(f"Frame {frame + 1}: events={ev}, state={game.to_state_dict()}")
    assert 0 <= game.left_paddle_y <= HEIGHT - PADDLE_HEIGHT
    assert 0 <= game.right_paddle_y <= HEIGHT - PADDLE_HEIGHT
    print("pong.py self-test PASSED")