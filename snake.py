#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Змейка — классическая игра в терминале (только стандартная библиотека).

Запуск:
    python3 snake.py

Управление:
    стрелки / WASD (или ЦФЫВ в русской раскладке) — движение
    P или пробел                                   — пауза
    R                                              — начать заново
    Q или Esc                                      — выход

Проверка логики без терминала:
    python3 snake.py --selftest
"""

from __future__ import annotations

import curses
import json
import os
import random
import sys

GAME_DIR = os.path.dirname(os.path.abspath(__file__))
HIGH_SCORE_PATH = os.path.join(GAME_DIR, ".highscore")

MIN_WIDTH = 30
MIN_HEIGHT = 12

UP = (0, -1)
DOWN = (0, 1)
LEFT = (-1, 0)
RIGHT = (1, 0)

KEY_DIRECTIONS = {
    curses.KEY_UP: UP,
    curses.KEY_DOWN: DOWN,
    curses.KEY_LEFT: LEFT,
    curses.KEY_RIGHT: RIGHT,
}

CHAR_DIRECTIONS = {
    "w": UP, "s": DOWN, "a": LEFT, "d": RIGHT,
    "ц": UP, "ы": DOWN, "ф": LEFT, "в": RIGHT,
}

PAUSE_KEYS = {"p", "з", " "}
RESTART_KEYS = {"r", "к"}
QUIT_KEYS = {"q", "й"}


# ---------------------------------------------------------------- логика игры


class SnakeGame:
    """Игровая логика без привязки к curses — удобно тестировать."""

    def __init__(self, width: int, height: int, rng: random.Random | None = None):
        if width < 8 or height < 6:
            raise ValueError("поле слишком маленькое")
        self.width = width
        self.height = height
        self.rng = rng or random.Random()
        self.reset()

    def reset(self) -> None:
        cx, cy = self.width // 2, self.height // 2
        self.snake = [(cx, cy), (cx - 1, cy), (cx - 2, cy)]
        self.direction = RIGHT
        self.pending: list[tuple[int, int]] = []
        self.score = 0
        self.alive = True
        self.won = False
        self.food: tuple[int, int] | None = None
        self._spawn_food()

    def turn(self, dx: int, dy: int) -> None:
        """Запомнить смену направления (разворот на 180° игнорируется)."""
        if (dx, dy) not in (UP, DOWN, LEFT, RIGHT):
            return
        last = self.pending[-1] if self.pending else self.direction
        if (dx, dy) == last or (dx == -last[0] and dy == -last[1]):
            return
        if len(self.pending) < 2:
            self.pending.append((dx, dy))

    def _spawn_food(self) -> None:
        occupied = set(self.snake)
        free = [(x, y) for y in range(self.height) for x in range(self.width)
                if (x, y) not in occupied]
        if not free:
            self.food = None
            self.won = True
            self.alive = False
            return
        self.food = self.rng.choice(free)

    def step(self) -> str:
        """Один шаг: 'ok' | 'eat' | 'dead' | 'win'."""
        if not self.alive:
            return "win" if self.won else "dead"

        if self.pending:
            self.direction = self.pending.pop(0)

        hx, hy = self.snake[0]
        nx, ny = hx + self.direction[0], hy + self.direction[1]

        if not (0 <= nx < self.width and 0 <= ny < self.height):
            self.alive = False
            return "dead"

        eats = (nx, ny) == self.food
        body = self.snake if eats else self.snake[:-1]  # хвост уходит с клетки
        if (nx, ny) in body:
            self.alive = False
            return "dead"

        self.snake.insert(0, (nx, ny))
        if eats:
            self.score += 1
            self._spawn_food()
            return "win" if self.won else "eat"

        self.snake.pop()
        return "ok"

    def speed_delay(self) -> float:
        """Пауза между шагами в секундах — уменьшается с ростом счёта."""
        return max(0.055, 0.13 - 0.004 * self.score)


# --------------------------------------------------------------- счёт рекорда


def load_high_score() -> int:
    try:
        with open(HIGH_SCORE_PATH, "r", encoding="utf-8") as fh:
            return int(json.load(fh).get("high", 0))
    except (OSError, ValueError, TypeError):
        return 0


def save_high_score(value: int) -> None:
    try:
        with open(HIGH_SCORE_PATH, "w", encoding="utf-8") as fh:
            json.dump({"high": int(value)}, fh)
    except OSError:
        pass


# -------------------------------------------------------------- отрисовка TUI


def _setup_colors() -> None:
    curses.start_color()
    try:
        curses.use_default_colors()
        bg = -1
    except curses.error:
        bg = curses.COLOR_BLACK
    curses.init_pair(1, curses.COLOR_GREEN, bg)   # голова
    curses.init_pair(2, curses.COLOR_CYAN, bg)    # тело
    curses.init_pair(3, curses.COLOR_RED, bg)     # еда
    curses.init_pair(4, curses.COLOR_YELLOW, bg)  # заголовок
    curses.init_pair(5, curses.COLOR_WHITE, bg)   # рамки и текст


def _put(scr, y: int, x: int, text: str, attr: int = 0) -> None:
    try:
        scr.addstr(y, x, text, attr)
    except curses.error:
        pass


def _direction_for(key: int) -> tuple[int, int] | None:
    if key in KEY_DIRECTIONS:
        return KEY_DIRECTIONS[key]
    if 0 <= key < 0x110000:
        try:
            ch = chr(key).lower()
        except ValueError:
            return None
        return CHAR_DIRECTIONS.get(ch)
    return None


def _draw_menu(scr, high: int, w: int, h: int) -> None:
    scr.erase()
    title = "S N A K E"
    subtitle = "змейка"
    lines = [
        (title, curses.color_pair(1) | curses.A_BOLD),
        (subtitle, curses.color_pair(2)),
        ("", 0),
        ("Стрелки / WASD — движение", curses.color_pair(5)),
        ("P — пауза,  R — заново,  Q — выход", curses.color_pair(5)),
        ("", 0),
        (f"Рекорд: {high}", curses.color_pair(4) | curses.A_BOLD),
        ("", 0),
        ("Нажмите любую клавишу, чтобы играть", curses.color_pair(3)),
    ]
    top = max(0, h // 2 - len(lines) // 2)
    for i, (text, attr) in enumerate(lines):
        x = max(0, (w - len(text)) // 2)
        _put(scr, top + i, x, text[: max(0, w - 1)], attr)
    scr.refresh()


def _draw(scr, game: SnakeGame, state: str, high: int) -> None:
    h, w = scr.getmaxyx()
    fw, fh = game.width, game.height
    scr.erase()

    _put(scr, 0, 1, " SNAKE ", curses.color_pair(4) | curses.A_BOLD)
    hud = f" Счёт: {game.score}   Рекорд: {high} "
    _put(scr, 0, max(1, w - len(hud) - 1), hud, curses.color_pair(5))

    _put(scr, 1, 0, "┌" + "─" * fw + "┐", curses.color_pair(5))
    for y in range(fh):
        _put(scr, 2 + y, 0, "│", curses.color_pair(5))
        _put(scr, 2 + y, fw + 1, "│", curses.color_pair(5))
    _put(scr, 2 + fh, 0, "└" + "─" * fw + "┘", curses.color_pair(5))

    if game.food is not None:
        fx, fy = game.food
        _put(scr, 2 + fy, 1 + fx, "●", curses.color_pair(3) | curses.A_BOLD)

    for i, (x, y) in enumerate(game.snake):
        attr = (curses.color_pair(1) | curses.A_BOLD) if i == 0 else curses.color_pair(2)
        _put(scr, 2 + y, 1 + x, "█", attr)

    messages = {
        "ready": ["Нажмите любую клавишу, чтобы начать"],
        "paused": ["ПАУЗА", "P — продолжить"],
        "over": ["ИГРА ОКОНЧЕНА", f"Счёт: {game.score}", "R — заново · Q — выход"],
        "win": ["ПОБЕДА!", f"Счёт: {game.score}", "R — заново · Q — выход"],
    }.get(state, [])

    if messages:
        top = 2 + fh // 2 - len(messages) // 2
        for i, line in enumerate(messages):
            x = 1 + max(0, (fw - len(line)) // 2)
            _put(scr, top + i, x, line, curses.color_pair(5) | curses.A_BOLD)

    footer = {
        "ready": " Стрелки/WASD — движение · любая клавиша — старт ",
        "playing": " Стрелки/WASD — движение · P — пауза · Q — выход ",
        "paused": " P — продолжить · Q — выход ",
        "over": " R — заново · Q — выход ",
        "win": " R — заново · Q — выход ",
    }.get(state, "")
    _put(scr, 2 + fh + 1, 1, footer[: max(0, w - 2)], curses.color_pair(5))

    scr.refresh()


def run(scr) -> None:
    _setup_colors()
    curses.curs_set(0)
    scr.keypad(True)

    high = load_high_score()
    game: SnakeGame | None = None
    state = "menu"

    while True:
        h, w = scr.getmaxyx()

        if h < MIN_HEIGHT or w < MIN_WIDTH:
            scr.erase()
            msg = f"Нужно окно не меньше {MIN_WIDTH}x{MIN_HEIGHT}"
            _put(scr, max(0, h // 2), max(0, (w - len(msg)) // 2), msg[: max(0, w - 1)])
            scr.refresh()
            scr.timeout(150)
            if scr.getch() in (ord("q"), 27):
                return
            continue

        if state == "menu":
            _draw_menu(scr, high, w, h)
            scr.timeout(-1)
            key = scr.getch()
            if key == curses.KEY_RESIZE:
                continue
            if key in (ord("q"), 27):
                return
            game = SnakeGame(w - 2, h - 4)
            state = "ready"
            continue

        assert game is not None
        scr.timeout(int(game.speed_delay() * 1000) if state == "playing" else 120)
        key = scr.getch()

        if key == curses.KEY_RESIZE:
            game = SnakeGame(w - 2, h - 4)
            state = "ready"
            continue
        if key == 27 or (0 <= key < 0x110000 and chr(key).lower() in QUIT_KEYS):
            return

        if state == "ready":
            if key != -1:
                state = "playing"
        elif state == "playing":
            direction = _direction_for(key)
            if direction is not None:
                game.turn(*direction)
            elif 0 <= key < 0x110000 and chr(key).lower() in PAUSE_KEYS:
                state = "paused"
            if state == "playing":
                result = game.step()
                if result in ("dead", "win"):
                    state = "over" if result == "dead" else "win"
                    if game.score > high:
                        high = game.score
                    save_high_score(high)
        elif state == "paused":
            if 0 <= key < 0x110000 and chr(key).lower() in PAUSE_KEYS:
                state = "playing"
        elif state in ("over", "win"):
            if 0 <= key < 0x110000 and chr(key).lower() in RESTART_KEYS:
                game = SnakeGame(w - 2, h - 4)
                state = "ready"

        _draw(scr, game, state, high)


# ------------------------------------------------------------------- selftest


def _selftest() -> int:
    import random as _random

    g = SnakeGame(10, 8, rng=_random.Random(0))
    assert len(g.snake) == 3, "стартовая длина змейки"

    start = g.snake[0]
    g.food = None
    assert g.step() == "ok"
    assert g.snake[0] == (start[0] + 1, start[1]), "движение вправо"
    assert len(g.snake) == 3, "длина не меняется без еды"

    g.turn(-1, 0)  # разворот запрещён
    assert g.pending == [], "разворот на 180 градусов игнорируется"
    g.turn(0, -1)
    assert g.pending == [(0, -1)], "поворот вверх поставлен в очередь"
    g.step()
    assert g.direction == (0, -1)

    g = SnakeGame(10, 8, rng=_random.Random(1))
    g.food = (g.snake[0][0] + 1, g.snake[0][1])
    assert g.step() == "eat", "поедание еды"
    assert g.score == 1 and len(g.snake) == 4, "змейка растёт"

    g = SnakeGame(10, 8, rng=_random.Random(2))
    g.snake = [(0, 0), (1, 0), (2, 0)]
    g.direction = LEFT
    g.food = None
    assert g.step() == "dead", "стена убивает"

    g = SnakeGame(10, 8, rng=_random.Random(3))
    g.snake = [(5, 5), (4, 5), (4, 6), (5, 6), (6, 6)]
    g.direction = DOWN
    g.food = None
    assert g.step() == "dead", "своё тело убивает"

    g = SnakeGame(8, 6, rng=_random.Random(4))
    g.snake = [(x, y) for y in range(6) for x in range(8)]
    g._spawn_food()
    assert g.food is None and g.won, "поле заполнено — победа"

    assert SnakeGame(10, 8).speed_delay() > SnakeGame(10, 8).speed_delay() - 0.001
    g = SnakeGame(10, 8, rng=_random.Random(5))
    g.score = 30
    assert g.speed_delay() >= 0.055, "скорость ограничена снизу"

    print("selftest: OK")
    return 0


def main() -> int:
    if "--selftest" in sys.argv:
        return _selftest()
    try:
        curses.wrapper(run)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
