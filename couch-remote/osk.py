"""Couch's on-screen keyboard for any game or app (PS + △).
server.py keeps the state and types the keys. Run as a script, this file only draws it: a window that never takes
focus, fed one state per line on stdin, gone when stdin closes or another app comes to the front.
(pygame, not tkinter: the installer leaves tkinter out.)"""

import collections
import json
import os
import sys
import threading
import time

LETTERS = ("1234567890", "qwertyuiop", "asdfghjkl@", "zxcvbnm._")  # then a ".com" key
SYMBOLS = ("!@#$%^&*()", "-_=+[]{}\\|", ";:'\"`~<>?/", ",.€£¥•…§°±")
# bottom row: (label, what it does, its controller button, width in keys)
COMMANDS = (("Shift", "shift", "l1", 1.4), ("#+=", "symbols", "l2", 1.4), ("Space", "space", "y", 2.8),
            ("Delete", "backspace", "x", 1.6), ("Next", "tab", "r1", 1.4), ("Enter", "enter", "r2", 1.4))
SHORTCUTS = ({button: does for _, does, button, _ in COMMANDS} | dict.fromkeys(("b", "options", "keyboard"), "close")
             | {"cursor_left": "left", "cursor_right": "right", "r3": "move"})  # the right stick, and pressing it


def new_state():
    return {"row": 1, "col": 0, "shift": False, "caps": False, "symbols": False, "top": False}


def rows(s):
    chars = SYMBOLS if s["symbols"] else LETTERS
    typed = [[(c, c, None, 1) for c in (r.upper() if s["shift"] else r)] for r in chars]
    if not s["symbols"]:
        typed[-1].append((".com", ".com", None, 1))
    names = {"shift": "Caps" if s["caps"] else "Shift", "symbols": "abc" if s["symbols"] else "#+="}
    return typed + [[(names.get(does, label), does, button, width) for label, does, button, width in COMMANDS]]


def _middle(row, col):
    return sum(k[3] for k in row[:col]) + row[col][3] / 2


def handle(s, button):
    """One controller button: updates s and returns (text to type, key to press, close)."""
    grid = rows(s)
    row, col = s["row"], s["col"]
    if button in ("left", "right"):
        s["col"] = (col + (1 if button == "right" else -1)) % len(grid[row])
    elif button in ("up", "down"):
        s["row"] = (row + (1 if button == "down" else -1)) % len(grid)
        new = grid[s["row"]]  # the key nearest under (or over) this one
        s["col"] = min(range(len(new)), key=lambda c: abs(_middle(new, c) - _middle(grid[row], col)))
    does = grid[row][col][1] if button == "a" else SHORTCUTS.get(button)
    if does == "close":
        return None, None, True
    if does == "shift":  # off, one capital, caps lock, off
        s["shift"], s["caps"] = not s["caps"], s["shift"] and not s["caps"]
    elif does == "symbols":
        s["symbols"] = not s["symbols"]
    elif does == "move":
        s["top"] = not s["top"]
    elif does == "space":
        return " ", None, False
    elif does in ("backspace", "tab", "enter", "left", "right"):
        return None, does, does == "enter"  # Enter means done: out of the way
    elif does:
        s["shift"] = s["caps"]  # one capital, like a phone, unless caps lock is on
        return does, None, False
    return None, None, False


# ---------------------------------------------------------------- drawing, in units of a 1000-wide panel

HEIGHT, PAD, GAP, KEY_H = 392, 24, 8, 56
OBSIDIAN, KEY, EDGE = (22, 13, 28), (43, 32, 48), (66, 52, 66)  # launcher.html's colours
INK, DIM, GOLD = (243, 230, 207), (191, 174, 150), (242, 184, 68)
SHAPES = {"a": (126, 166, 255), "b": (255, 111, 125), "x": (240, 139, 216), "y": (67, 214, 176)}  # ✕ ○ □ △


def draw(pygame, s, width):
    k = width * 2 / 1000  # drawn at double size and smoothed down: pygame's rounded corners are jagged
    surface = pygame.Surface((width * 2, round(HEIGHT * k)))
    surface.fill(OBSIDIAN)
    big, small, tiny = (pygame.font.SysFont("segoeuisemibold,segoeui", round(n * k)) for n in (30, 21, 14))

    def box(x, y, w, h):
        return pygame.Rect(round(x * k), round(y * k), round(w * k), round(h * k))

    def text(font, string, colour, center):
        image = font.render(string, True, colour)
        surface.blit(image, image.get_rect(center=center))

    def glyph(button, cx, cy, colour):
        """The controller button, as printed on a DualSense."""
        r, line = 8 * k, max(1, round(2.4 * k))
        if button == "a":
            for d in (-1, 1):
                pygame.draw.line(surface, colour, (cx - r, cy - r * d), (cx + r, cy + r * d), line)
        elif button == "b":
            pygame.draw.circle(surface, colour, (cx, cy), r * 1.15, line)
        elif button == "x":
            pygame.draw.rect(surface, colour, (cx - r, cy - r, 2 * r, 2 * r), line, border_radius=round(k))
        elif button == "y":
            pygame.draw.polygon(surface, colour, [(cx, cy - r * 1.2), (cx + r * 1.15, cy + r * .8),
                                                  (cx - r * 1.15, cy + r * .8)], line)
        else:  # L1, L2, R1, R2, R3, the right stick
            badge = pygame.Rect(0, 0, 30 * k, 21 * k)
            badge.center = (cx, cy)
            pygame.draw.rect(surface, colour, badge, max(1, round(1.4 * k)), border_radius=round(7 * k))
            text(tiny, button.upper(), colour, badge.center)

    focus = None
    for r, row in enumerate(rows(s)):
        x, y = PAD, PAD + r * (KEY_H + GAP)
        unit = (1000 - 2 * PAD - (len(row) - 1) * GAP) / 10
        for c, (label, does, button, span) in enumerate(row):
            key = (box(x, y, unit * span, KEY_H), label, does, button)
            x += unit * span + GAP
            if (r, c) == (s["row"], s["col"]):
                focus = key  # drawn last, so its glow lies over its neighbours
            else:
                _key(pygame, surface, k, key, False, s, big, small, text, glyph)
    _key(pygame, surface, k, focus, True, s, big, small, text, glyph)

    y = (HEIGHT - 28) * k
    type_with, close_with = ("b", "a") if s.get("swap") else ("a", "b")  # the Controls menu's ✕/○ swap
    hints = ((type_with, "Type"), (close_with, "Close"), ("rs", "Cursor"), ("r3", "Move up" if not s["top"] else "Move down"))
    for x, (button, label) in zip((262, 370, 486, 626), hints):
        glyph(button, x * k, y, SHAPES.get(button, DIM))
        text(small, label, DIM, ((x + 24) * k + small.size(label)[0] / 2, y))
    return pygame.transform.smoothscale(surface, (width, round(HEIGHT * width / 1000)))


def _key(pygame, surface, k, key, focused, s, big, small, text, glyph):
    rect, label, does, button = key
    radius = round(11 * k)
    if focused:  # the launcher's focus: a cream key, a gold ring, a soft glow
        glow = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        for spread, alpha in ((14, 18), (10, 28), (6, 44)):
            pygame.draw.rect(glow, (*GOLD, alpha), rect.inflate(2 * spread * k, 2 * spread * k),
                             border_radius=radius + round(spread * k))
        surface.blit(glow, (0, 0))
        pygame.draw.rect(surface, GOLD, rect.inflate(7 * k, 7 * k), border_radius=radius + round(3 * k))
    pygame.draw.rect(surface, INK if focused else KEY, rect, border_radius=radius)
    if not focused:
        pygame.draw.rect(surface, EDGE, rect, max(1, round(k)), border_radius=radius)
    ink = OBSIDIAN if focused else INK
    if not button:
        return text(big, label, ink, rect.center)
    image = small.render(label, True, ink)
    icon, space = 30 * k, 9 * k
    left = rect.centerx - (icon + space + image.get_width()) / 2
    glyph(button, left + icon / 2, rect.centery, OBSIDIAN if focused else SHAPES.get(button, DIM))
    surface.blit(image, image.get_rect(midleft=(left + icon + space, rect.centery)))
    if does == "shift" and s["shift"]:  # on: a gold bar, as well as the capitals
        bar = pygame.Rect(0, 0, 34 * k, 4 * k)
        bar.midbottom = (rect.centerx, rect.bottom - 5 * k)
        pygame.draw.rect(surface, GOLD, bar, border_radius=round(2 * k))


# ---------------------------------------------------------------- the window

def place(screen, top):
    """(x, y, width, height) on a screen given as (left, top, right, bottom): centred, near its bottom or top edge."""
    left, upper, right, lower = screen
    sw, sh = right - left, lower - upper
    w = round(min(sw * .56, sh * .42 * 1000 / HEIGHT))  # the second limit is for ultrawide screens
    h = round(w * HEIGHT / 1000)
    margin = sh // 30  # from the screen's edge, not the taskbar's: apps here are full screen
    return left + (sw - w) // 2, upper + margin if top else lower - h - margin, w, h


def screen_of(user32, window):
    """The whole of the screen that window is on, as (left, top, right, bottom), or None if Windows can't say."""
    import ctypes
    from ctypes import wintypes

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                    ("dwFlags", wintypes.DWORD)]

    info = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    user32.MonitorFromWindow.restype = ctypes.c_void_p
    user32.GetMonitorInfoW.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
    if not user32.GetMonitorInfoW(user32.MonitorFromWindow(window, 2), ctypes.byref(info)):  # 2: the nearest screen
        return None  # one was just unplugged
    r = info.rcMonitor
    return r.left, r.top, r.right, r.bottom


def main():
    os.environ.update(PYGAME_HIDE_SUPPORT_PROMPT="1", SDL_WINDOW_NO_ACTIVATION_WHEN_SHOWN="1")
    import ctypes
    from ctypes import wintypes

    import pygame

    user32 = ctypes.windll.user32
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # real pixels, on screens with different scaling too
    user32.GetForegroundWindow.restype = wintypes.HWND

    def owner(h):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        return pid.value

    under = user32.GetForegroundWindow()
    app = owner(under)
    pygame.display.init()
    pygame.font.init()

    def make_window(w, h):
        surface = pygame.display.set_mode((w, h), pygame.NOFRAME | pygame.HIDDEN)
        window = wintypes.HWND(pygame.display.get_wm_info()["window"])
        # never takes focus (the keys must land in the app), no taskbar button
        user32.SetWindowLongW(window, -20, user32.GetWindowLongW(window, -20) | 0x08000000 | 0x80)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(window, 33, ctypes.byref(ctypes.c_int(2)), 4)  # rounded corners
        return surface, window

    latest, closed = collections.deque(maxlen=1), threading.Event()

    def read():
        for line in sys.stdin:
            latest.append(json.loads(line))
        closed.set()

    threading.Thread(target=read, daemon=True).start()
    surface = window = state = picture = None
    while not closed.is_set():
        front = user32.GetForegroundWindow()
        if front and owner(front) != app:
            break
        pygame.event.pump()
        if latest:
            state, picture = latest.popleft(), None
        on = state and screen_of(user32, front or under)
        if on:
            # worked out afresh each time: the app can change screen or resolution, and R3 moves us
            x, y, w, h = place(on, state["top"])
            if not surface or surface.get_size() != (w, h):
                (surface, window), picture = make_window(w, h), None
            at = wintypes.RECT()
            user32.GetWindowRect(window, ctypes.byref(at))
            if (at.left, at.top, at.right - at.left, at.bottom - at.top) != (x, y, w, h) \
                    or not user32.IsWindowVisible(window):
                user32.SetWindowPos(window, None, x, y, w, h, 0x4 | 0x10 | 0x40)  # show, without taking focus
            if not user32.GetWindowLongW(window, -20) & 0x8:  # not above the app yet
                # from a background process "topmost" is silently ignored unless "not topmost" comes first
                for order in (-2, -1):
                    user32.SetWindowPos(window, wintypes.HWND(order), 0, 0, 0, 0, 0x1 | 0x2 | 0x10)
            picture = picture or draw(pygame, state, w)
            surface.blit(picture, (0, 0))
            pygame.display.flip()
        time.sleep(.02)


if __name__ == "__main__":
    main()
