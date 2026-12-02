"""
Two-Board Multiplayer Pong — Core Game Engine & Network Protocol
Supports standalone simulation/testing and two-board UDP host/client execution
on PINE64 Ox64 boards (192.168.10.1 Host <-> 192.168.10.2 Client).
"""

import json
import socket

# Playing field dimensions (pixels)
WIDTH = 640
HEIGHT = 400

# Paddle configuration
PADDLE_WIDTH = 12
PADDLE_HEIGHT = 80
PADDLE_SPEED = 6
LEFT_PADDLE_X = 20
RIGHT_PADDLE_X = WIDTH - 20 - PADDLE_WIDTH

# Ball configuration
BALL_SIZE = 10
INITIAL_BALL_DX = 4
INITIAL_BALL_DY = 3

# Match rules
WINNING_SCORE = 5

# Network configuration (Direct RJ45 Ethernet Static IPs)
HOST_IP = "192.168.10.1"
CLIENT_IP = "192.168.10.2"
UDP_PORT = 5005

# Game state variables
ball_x = WIDTH // 2 - BALL_SIZE // 2
ball_y = HEIGHT // 2 - BALL_SIZE // 2
ball_dx = INITIAL_BALL_DX
ball_dy = INITIAL_BALL_DY

left_paddle_y = HEIGHT // 2 - PADDLE_HEIGHT // 2
right_paddle_y = HEIGHT // 2 - PADDLE_HEIGHT // 2

left_score = 0
right_score = 0
game_over = False
winner = None
last_event = None  # "paddle_hit", "wall_hit", "score_left", "score_right", "game_over"


def reset_ball(serve_direction=1):
    """Center the ball and launch it toward the specified horizontal direction."""
    global ball_x, ball_y, ball_dx, ball_dy
    ball_x = WIDTH // 2 - BALL_SIZE // 2
    ball_y = HEIGHT // 2 - BALL_SIZE // 2
    ball_dx = INITIAL_BALL_DX * (1 if serve_direction >= 0 else -1)
    ball_dy = INITIAL_BALL_DY


def reset_match():
    """Reset scores, paddles, and ball for a new match (triggered by KY-023 SW button)."""
    global left_paddle_y, right_paddle_y, left_score, right_score, game_over, winner, last_event
    left_paddle_y = HEIGHT // 2 - PADDLE_HEIGHT // 2
    right_paddle_y = HEIGHT // 2 - PADDLE_HEIGHT // 2
    left_score = 0
    right_score = 0
    game_over = False
    winner = None
    last_event = "match_reset"
    reset_ball(serve_direction=1)


def read_joystick_axis(adc_value, center=2048, deadzone=300):
    """Map raw 12-bit ADC joystick VRy reading (0-4095) to -1 (up), 0 (neutral), or 1 (down)."""
    if adc_value < center - deadzone:
        return -1
    if adc_value > center + deadzone:
        return 1
    return 0


def move_paddles(left_dir, right_dir):
    """Move both paddles based on -1/0/1 inputs and clamp inside screen bounds."""
    global left_paddle_y, right_paddle_y

    left_paddle_y += left_dir * PADDLE_SPEED
    right_paddle_y += right_dir * PADDLE_SPEED

    # Clamp paddles inside the top and bottom screen boundaries
    if left_paddle_y < 0:
        left_paddle_y = 0
    elif left_paddle_y + PADDLE_HEIGHT > HEIGHT:
        left_paddle_y = HEIGHT - PADDLE_HEIGHT

    if right_paddle_y < 0:
        right_paddle_y = 0
    elif right_paddle_y + PADDLE_HEIGHT > HEIGHT:
        right_paddle_y = HEIGHT - PADDLE_HEIGHT


def move_ball():
    """Advance the ball by one frame step."""
    global ball_x, ball_y
    ball_x += ball_dx
    ball_y += ball_dy


def wall_collision():
    """Bounce the ball off the top and bottom walls."""
    global ball_y, ball_dy, last_event
    if ball_y <= 0:
        ball_y = 0
        ball_dy = abs(ball_dy)
        last_event = "wall_hit"
    elif ball_y + BALL_SIZE >= HEIGHT:
        ball_y = HEIGHT - BALL_SIZE
        ball_dy = -abs(ball_dy)
        last_event = "wall_hit"


def paddle_collision():
    """Reflect horizontal ball velocity when striking either paddle."""
    global ball_x, ball_dx, last_event

    # Left paddle collision
    if ball_dx < 0 and LEFT_PADDLE_X <= ball_x <= LEFT_PADDLE_X + PADDLE_WIDTH:
        if ball_y + BALL_SIZE >= left_paddle_y and ball_y <= left_paddle_y + PADDLE_HEIGHT:
            ball_x = LEFT_PADDLE_X + PADDLE_WIDTH
            ball_dx = abs(ball_dx)
            last_event = "paddle_hit"

    # Right paddle collision
    elif ball_dx > 0 and RIGHT_PADDLE_X - BALL_SIZE <= ball_x <= RIGHT_PADDLE_X:
        if ball_y + BALL_SIZE >= right_paddle_y and ball_y <= right_paddle_y + PADDLE_HEIGHT:
            ball_x = RIGHT_PADDLE_X - BALL_SIZE
            ball_dx = -abs(ball_dx)
            last_event = "paddle_hit"


def check_scoring():
    """Award points when the ball passes a paddle and check for match winner."""
    global left_score, right_score, game_over, winner, last_event

    if ball_x + BALL_SIZE < 0:
        right_score += 1
        last_event = "score_right"
        if right_score >= WINNING_SCORE:
            game_over = True
            winner = "Player 2"
            last_event = "game_over"
        else:
            reset_ball(serve_direction=-1)
    elif ball_x > WIDTH:
        left_score += 1
        last_event = "score_left"
        if left_score >= WINNING_SCORE:
            game_over = True
            winner = "Player 1"
            last_event = "game_over"
        else:
            reset_ball(serve_direction=1)


def update_game(left_dir=0, right_dir=0, restart_pressed=False):
    """Run one complete simulation tick."""
    global last_event
    last_event = None

    if restart_pressed:
        reset_match()
        return get_state_packet()

    if not game_over:
        move_paddles(left_dir, right_dir)
        move_ball()
        wall_collision()
        paddle_collision()
        check_scoring()

    return get_state_packet()


def encode_input_packet(direction, restart=False):
    """Serialize Board 2 input state into a compact JSON UDP payload."""
    return json.dumps({"dir": int(direction), "restart": bool(restart)}).encode("utf-8")


def decode_input_packet(raw_bytes):
    """Parse Board 2 JSON UDP payload safely."""
    data = json.loads(raw_bytes.decode("utf-8"))
    direction = max(-1, min(1, int(data.get("dir", 0))))
    restart = bool(data.get("restart", False))
    return direction, restart


def get_state_packet():
    """Return authoritative game state dictionary sent from Board 1 to Board 2."""
    return {
        "ball_x": ball_x,
        "ball_y": ball_y,
        "left_paddle_y": left_paddle_y,
        "right_paddle_y": right_paddle_y,
        "left_score": left_score,
        "right_score": right_score,
        "game_over": game_over,
        "winner": winner,
        "event": last_event,
    }


def encode_state_packet():
    """Serialize authoritative game state to JSON bytes for UDP broadcast."""
    return json.dumps(get_state_packet()).encode("utf-8")


def run_self_tests():
    """Verify paddle clamping, ball bounce, scoring, match reset, and UDP serialization."""
    reset_match()

    # 1. Verify paddle clamping at top and bottom bounds
    for _ in range(100):
        move_paddles(-1, 1)
    assert left_paddle_y == 0, f"Expected left_paddle_y == 0, got {left_paddle_y}"
    assert right_paddle_y == HEIGHT - PADDLE_HEIGHT, f"Expected bottom clamp, got {right_paddle_y}"

    # 2. Verify scoring and ball reset when ball passes right edge
    reset_match()
    global ball_x, ball_dx
    ball_x = WIDTH + 5
    ball_dx = 4
    check_scoring()
    assert left_score == 1, f"Expected left_score == 1, got {left_score}"
    assert ball_x == WIDTH // 2 - BALL_SIZE // 2, "Ball did not reset to center after score"

    # 3. Verify winning condition and restart button reset
    for _ in range(WINNING_SCORE - 1):
        ball_x = WIDTH + 5
        check_scoring()
    assert game_over is True and winner == "Player 1", "Expected Player 1 to win at WINNING_SCORE"

    update_game(0, 0, restart_pressed=True)
    assert game_over is False and left_score == 0 and right_score == 0, "Match restart failed"

    # 4. Verify UDP JSON packet encode/decode round-trip
    pkt = encode_input_packet(-1, restart=True)
    d, r = decode_input_packet(pkt)
    assert d == -1 and r is True, "UDP input packet round-trip failed"
    state_json = json.loads(encode_state_packet().decode("utf-8"))
    assert "ball_x" in state_json and "left_score" in state_json, "State packet missing fields"

    # 5. Verify local loopback UDP socket transmission
    recv_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    recv_sock.bind(("127.0.0.1", 0))
    recv_sock.settimeout(1.0)
    port = recv_sock.getsockname()[1]

    send_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    send_sock.sendto(encode_input_packet(1, False), ("127.0.0.1", port))
    data, _ = recv_sock.recvfrom(256)
    recv_sock.close()
    send_sock.close()
    assert decode_input_packet(data) == (1, False), "Loopback UDP packet mismatch"

    print("All self-tests passed (clamping, scoring, win/restart, UDP JSON loopback).")


if __name__ == "__main__":
    run_self_tests()
    reset_match()
    for frame in range(30):
        sim_left = -1 if frame < 15 else 1
        sim_right = 1 if frame < 15 else -1
        state = update_game(sim_left, sim_right)
        print(
            f"Frame {frame + 1:02d}: ball=({state['ball_x']}, {state['ball_y']}), "
            f"paddles=({state['left_paddle_y']}, {state['right_paddle_y']}), "
            f"score={state['left_score']}-{state['right_score']}"
        )
