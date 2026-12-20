import socket
import json
import threading
import time
import random
import math

WIDTH, HEIGHT = 800, 600
BALL_SPEED = 5
PADDLE_SPEED = 10
COUNTDOWN_START = 3

# --- Константи колізій (мусять збігатися з клієнтом) ---
BALL_RADIUS = 15
PADDLE_WIDTH = 20
PADDLE_HEIGHT = 100
PADDLE1_X = 20
PADDLE2_X = WIDTH - 40


def circle_rect_collision(cx, cy, r, vx, vy, rx, ry, rw, rh):
    """
    Колізія кола (cx, cy, r) з прямокутником (rx, ry, rw, rh).
    Повертає (nx, ny, penetration) або None.
    vx, vy потрібні лише для випадку, коли центр м'яча вже всередині
    прямокутника (глибоке проникнення) — щоб виштовхнути м'яча назад,
    звідки він прилетів.
    """
    closest_x = max(rx, min(cx, rx + rw))
    closest_y = max(ry, min(cy, ry + rh))
    dx = cx - closest_x
    dy = cy - closest_y
    dist_sq = dx * dx + dy * dy

    if dist_sq > r * r:
        return None

    if dist_sq > 0:
        dist = math.sqrt(dist_sq)
        return (dx / dist, dy / dist, r - dist)

    # Центр м'яча всередині прямокутника — виштовхуємо за напрямком,
    # протилежним до швидкості (тобто «звідки прилетів»).
    to_left   = cx - rx
    to_right  = (rx + rw) - cx
    to_top    = cy - ry
    to_bottom = (ry + rh) - cy

    if abs(vx) >= abs(vy):
        if vx > 0:
            return ( 1.0, 0.0, to_right + r)
        else:
            return (-1.0, 0.0, to_left  + r)
    else:
        if vy > 0:
            return (0.0,  1.0, to_bottom + r)
        else:
            return (0.0, -1.0, to_top    + r)


def reflect_velocity(vx, vy, nx, ny):
    """Дзеркальне відбиття швидкості відносно одиничної нормалі."""
    dot = vx * nx + vy * ny
    return vx - 2 * dot * nx, vy - 2 * dot * ny


class GameServer:
    def __init__(self, host='localhost', port=8080):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.bind((host, port))
        self.server.listen(2)
        print("🎮 Server started")

        self.clients = {0: None, 1: None}
        self.connected = {0: False, 1: False}
        self.lock = threading.Lock()
        self.reset_game_state()
        self.sound_event = None

    def reset_game_state(self):
        self.paddles = {0: 250, 1: 250}
        self.scores = [0, 0]
        self.ball = {
            "x": WIDTH // 2,
            "y": HEIGHT // 2,
            "vx": BALL_SPEED * random.choice([-1, 1]),
            "vy": BALL_SPEED * random.choice([-1, 1]),
        }
        self.countdown = COUNTDOWN_START
        self.game_over = False
        self.winner = None
        self.sound_event = None

    def reset_ball(self):
        self.ball = {
            "x": WIDTH // 2,
            "y": HEIGHT // 2,
            "vx": BALL_SPEED * random.choice([-1, 1]),
            "vy": BALL_SPEED * random.choice([-1, 1]),
        }

    def handle_client(self, pid):
        conn = self.clients[pid]
        buffer = ""
        try:
            while True:
                data = conn.recv(64).decode()
                if not data:
                    break
                buffer += data
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    line = line.strip()
                    with self.lock:
                        if line == "UP":
                            # ВАЖЛИВО: було max(60, ...) — не давало доїхати до верху
                            self.paddles[pid] = max(0, self.paddles[pid] - PADDLE_SPEED)
                        elif line == "DOWN":
                            self.paddles[pid] = min(HEIGHT - PADDLE_HEIGHT,
                                                    self.paddles[pid] + PADDLE_SPEED)
        except:
            pass
        finally:
            with self.lock:
                self.connected[pid] = False
                if not self.game_over:
                    self.game_over = True
                    self.winner = 1 - pid
                    print(f"Гравець {pid} відключився. Переміг гравець {1 - pid}.")

    def broadcast_state(self):
        state = json.dumps({
            "paddles": self.paddles,
            "ball": self.ball,
            "scores": self.scores,
            "countdown": max(self.countdown, 0),
            "winner": self.winner if self.game_over else None,
            "sound_event": self.sound_event,
        }) + "\n"
        for pid, conn in self.clients.items():
            if conn:
                try:
                    conn.sendall(state.encode())
                except:
                    self.connected[pid] = False

    def ball_logic(self):
        # --- Відлік ---
        while self.countdown > 0:
            time.sleep(1)
            with self.lock:
                self.countdown -= 1
                self.broadcast_state()

        # --- Основний цикл ---
        while not self.game_over:
            with self.lock:
                ball = self.ball
                ball['x'] += ball['vx']
                ball['y'] += ball['vy']

                event = None

                # --- ВЕРХНЯ / НИЖНЯ СТІНИ ---
                # Клампимо позицію + примусово робимо правильний знак швидкості.
                if ball['y'] - BALL_RADIUS <= 0:
                    ball['y'] = BALL_RADIUS
                    ball['vy'] = abs(ball['vy'])
                    event = "wall_hit"
                elif ball['y'] + BALL_RADIUS >= HEIGHT:
                    ball['y'] = HEIGHT - BALL_RADIUS
                    ball['vy'] = -abs(ball['vy'])
                    event = "wall_hit"

                # --- ЛІВА ПЛАТФОРМА ---
                hit = circle_rect_collision(
                    ball['x'], ball['y'], BALL_RADIUS,
                    ball['vx'], ball['vy'],
                    PADDLE1_X, self.paddles[0], PADDLE_WIDTH, PADDLE_HEIGHT
                )
                if hit is not None:
                    nx, ny, pen = hit
                    # 1) виштовхнути з перекриття (прибирає «залипання» на куточку)
                    ball['x'] += nx * pen
                    ball['y'] += ny * pen
                    # 2) відбити ТІЛЬКИ якщо м'яч летить У платформу
                    if ball['vx'] * nx + ball['vy'] * ny < 0:
                        ball['vx'], ball['vy'] = reflect_velocity(
                            ball['vx'], ball['vy'], nx, ny
                        )
                    event = 'platform_hit'

                # --- ПРАВА ПЛАТФОРМА ---
                hit = circle_rect_collision(
                    ball['x'], ball['y'], BALL_RADIUS,
                    ball['vx'], ball['vy'],
                    PADDLE2_X, self.paddles[1], PADDLE_WIDTH, PADDLE_HEIGHT
                )
                if hit is not None:
                    nx, ny, pen = hit
                    ball['x'] += nx * pen
                    ball['y'] += ny * pen
                    if ball['vx'] * nx + ball['vy'] * ny < 0:
                        ball['vx'], ball['vy'] = reflect_velocity(
                            ball['vx'], ball['vy'], nx, ny
                        )
                    event = 'platform_hit'

                self.sound_event = event

                # --- ГОЛ ---
                if ball['x'] < 0:
                    self.scores[1] += 1
                    self.reset_ball()
                elif ball['x'] > WIDTH:
                    self.scores[0] += 1
                    self.reset_ball()

                # --- ПЕРЕМОГА ---
                if self.scores[0] >= 2:
                    self.game_over = True
                    self.winner = 0
                elif self.scores[1] >= 2:
                    self.game_over = True
                    self.winner = 1

                self.broadcast_state()
                self.sound_event = None
            time.sleep(0.016)

    def accept_players(self):
        for pid in [0, 1]:
            print(f"Очікуємо гравця {pid}...")
            conn, _ = self.server.accept()
            self.clients[pid] = conn
            conn.sendall((str(pid) + "\n").encode())
            self.connected[pid] = True
            print(f"Гравець {pid} приєднався")
            threading.Thread(target=self.handle_client, args=(pid,), daemon=True).start()

    def run(self):
        while True:
            self.accept_players()
            self.reset_game_state()
            threading.Thread(target=self.ball_logic, daemon=True).start()
    

            while not self.game_over and all(self.connected.values()):
                time.sleep(0.1)

            print(f"Гравець {self.winner} переміг!")
            time.sleep(5)


            
            for pid in [0, 1]:
                try:
                    self.clients[pid].close()
                except:
                    pass
                self.clients[pid] = None
                self.connected[pid] = False
        


GameServer().run()