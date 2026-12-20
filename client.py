from time import sleep
from turtle import clear

from pygame import *
import socket
import json
from threading import Thread

import pygame

# --- ПУГАМЕ НАЛАШТУВАННЯ ---
WIDTH, HEIGHT = 800, 600
BALL_RADIUS = 15
PADDLE_WIDTH = 20
PADDLE_HEIGHT = 100

init()
screen = display.set_mode((WIDTH, HEIGHT))
clock = time.Clock()
display.set_caption("Пінг-Понг")


# --- СЕРВЕР ---
def connect_to_server():
    while True:
        try:
            client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client.connect(('localhost', 8080))
            buffer = ""
            game_state = {}
            my_id = int(client.recv(24).decode().strip())
            return my_id, game_state, buffer, client
        except:
            pass


def receive():
    global buffer, game_state, game_over
    while not game_over:
        try:
            data = client.recv(1024).decode()
            if not data:
                break
            buffer += data
            while "\n" in buffer:
                packet, buffer = buffer.split("\n", 1)
                if packet.strip():
                    game_state = json.loads(packet)
        except:
            game_state["winner"] = -1
            break


# --- ШРИФТИ ---
font_win = font.Font("static/JetBrainsMono-Bold.ttf", 50)
restart_text = font.Font("static/JetBrainsMono-Bold.ttf", 50)
font_main = font.Font(None, 36)

# --- ЗОБРАЖЕННЯ ---
ball_angle = 0
BALL_ROTATE_SPEED = 6

img_ball = image.load("Add for Ping-Pong/All Tennis_ball – копія (2) (1).png")
img_ball = pygame.transform.scale(img_ball, (BALL_RADIUS * 2, BALL_RADIUS * 2))
ball_base_img = img_ball
img_background = image.load("backround.png")
img_background = pygame.transform.scale(img_background, (800, 600))

# img_paddle1 = image.load("Add for Ping-Pong/Art ping pong/blue_plat.png")
# img_paddle1 = pygame.transform.scale(img_paddle1, (PADDLE_WIDTH, PADDLE_HEIGHT))

# img_paddle2 = image.load("Add for Ping-Pong/Art ping pong/red_plat.png")
# img_paddle2 = pygame.transform.scale(img_paddle2, (PADDLE_WIDTH, PADDLE_HEIGHT))

# --- ЗВУКИ ---
mixer.init()
efect_wald = mixer.Sound("dragon-studio-tennis-ball-hit-386155.mp3")
efect_wald.set_volume(0.5)
efect_platform = mixer.Sound("dragon-studio-zipper-switch-570434.mp3")
efect_platform.set_volume(0.5)

# --- Музика ---
music = mixer.music.load("Armin van Buuren - Ping Pong (Arena Mix) (balki.org).mp3")
pygame.mixer.music.set_volume(0.05)
pygame.mixer.music.play(-1)


# --- МЕНЮ ---
BTN_RECT = Rect(WIDTH // 2 - 120, HEIGHT // 2 - 35, 240, 70)


def draw_menu(waiting=False):
    """Малює екран меню. Якщо waiting=True — під кнопкою показує 'Очікування гравців...'."""
    screen.blit(img_background, (0, 0))

    # Заголовок
    title_text = font_win.render("ПІНГ-ПОНГ", True, (255, 255, 255))
    title_rect = title_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 120))
    screen.blit(title_text, title_rect)

    # Кнопка "Грати"
    draw.rect(screen, (70, 190, 70), BTN_RECT, border_radius=15)
    draw.rect(screen, (255, 255, 255), BTN_RECT, 3, border_radius=15)

    btn_text = font_main.render("Грати", True, (255, 255, 255))
    btn_text_rect = btn_text.get_rect(center=BTN_RECT.center)
    screen.blit(btn_text, btn_text_rect)

    # Напис під кнопкою
    if waiting:
        waiting_text = font_main.render("Очікування гравців...", True, (255, 255, 255))
        # BTN_RECT.bottom — нижній край кнопки; додаємо відступ 30px
        waiting_rect = waiting_text.get_rect(
            center=(WIDTH // 2, BTN_RECT.bottom + 30)
        )
        screen.blit(waiting_text, waiting_rect)


def show_menu():
    while True:
        mouse_pos = mouse.get_pos()

        for e in event.get():
            if e.type == QUIT:
                quit()
                exit()
            if e.type == MOUSEBUTTONDOWN and e.button == 1:
                if BTN_RECT.collidepoint(mouse_pos):
                    return  # Виходимо з меню та починаємо гру

        draw_menu(waiting=False)
        display.update()
        clock.tick(60)


# --- ЗАПУСК ---
show_menu()

# --- ГРА ---
game_over = False
winner = None
you_winner = None
my_id, game_state, buffer, client = connect_to_server()
Thread(target=receive, daemon=True).start()

while True:
    for e in event.get():
        if e.type == QUIT:
            quit()
            exit()

    # --- Відлік ---
    if "countdown" in game_state and game_state["countdown"] > 0:
        screen.fill((0, 0, 0))
        countdown_text = font.Font(None, 72).render(
            str(game_state["countdown"]), True, (255, 255, 255)
        )
        countdown_rect = countdown_text.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        screen.blit(countdown_text, countdown_rect)
        display.update()
        clock.tick(60)
        continue

    # --- Екран перемоги ---
    if "winner" in game_state and game_state["winner"] is not None:
        pygame.mixer.music.unpause()
        screen.fill((20, 20, 20))
        
        if you_winner is None:
            you_winner = (game_state["winner"] == my_id)
            
        if you_winner:
            text = "Перемога! Юху!"
            color = (0, 200, 0)
        else:
            text = "Поразка! Лузер!"
            color = (200, 0, 0)
        pygame.mixer.music.stop()

        win_text = font_win.render(text, True, color)
        text_rect = win_text.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        screen.blit(win_text, text_rect)
        
         # Затримка перед показом кнопки рестарту
        restart_text = font_win.render('К - рестарт', True, (255, 215, 0),)
        restart_rect = restart_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 120))
        screen.blit(restart_text, restart_rect)

        keys = key.get_pressed()
        if keys[K_k]:  # латинська K (на клавіатурі це та сама клавіша, що й українська «К»)
            game_over = True
            try:
                client.close()
            except OSError:
                pass
            game_over = False
            winner = None
            you_winner = None
            my_id, game_state, buffer, client = connect_to_server()
            Thread(target=receive, daemon=True).start()
            pygame.mixer.music.play(-1)

        display.update()
        clock.tick(60)
        continue

    # --- Ігрове поле ---
    if game_state:
        screen.blit(img_background, (0, 0))

        draw.rect(screen, (0, 0, 255),
                  (20, game_state['paddles']['0'], PADDLE_WIDTH, PADDLE_HEIGHT),
                  border_radius=20)
        draw.rect(screen, (255, 0, 0),
                  (WIDTH - 40, game_state['paddles']['1'], PADDLE_WIDTH, PADDLE_HEIGHT),
                  border_radius=20)

        ball_angle = (ball_angle + BALL_ROTATE_SPEED) % 360
        rotated_ball = pygame.transform.rotate(ball_base_img, ball_angle)

        screen.blit(rotated_ball,
            (game_state['ball']['x'] - rotated_ball.get_width() // 2,
             game_state['ball']['y'] - rotated_ball.get_height() // 2))

        score_text = font_main.render(
            f"{game_state['scores'][0]} : {game_state['scores'][1]}",
            True, (255, 255, 255)
        )
        score_rect = score_text.get_rect(center=(WIDTH // 2, 35))
        screen.blit(score_text, score_rect)

        if game_state.get('sound_event'):
            if game_state['sound_event'] == 'wall_hit':
                efect_wald.play()
            elif game_state['sound_event'] == 'platform_hit':
                efect_platform.play()

    else:
        # Ще немає стану від сервера — показуємо те саме меню,
        # але з написом "Очікування гравців..." під кнопкою.
        draw_menu(waiting=True)

    display.update()
    clock.tick(60)

    # --- Керування ---
    keys = key.get_pressed()
    if keys[K_w]:
        try:
            client.send(b"UP\n")
        except:
            pass
    elif keys[K_s]:
        try:
            client.send(b"DOWN\n")
        except:
            pass
