"""A small note in the screen's top corner when a controller's battery runs low in a game or app.
server.py runs this as a script. It makes no sound, never takes focus, and clicks pass through it."""

import ctypes
import os
import time
from ctypes import wintypes

import osk

SECONDS = 4


def place(screen):
    """(x, y, width, height) on a screen given as (left, top, right, bottom): small, in its top right corner."""
    left, top, right, bottom = screen
    h = min(bottom - top, (right - left) * 9 // 16) // 22  # the second limit is for tall screens
    w, margin = h * 6, h // 2
    return right - w - margin, top + margin, w, h


def draw(pygame, surface):
    h = surface.get_height()
    surface.fill(osk.OBSIDIAN)
    body = pygame.Rect(round(h * .35), round(h * .32), round(h * .7), round(h * .36))
    pygame.draw.rect(surface, osk.INK, body, max(1, h // 20))
    pygame.draw.rect(surface, osk.INK, (body.right, body.centery - h * .08, h * .07, h * .16))
    pygame.draw.rect(surface, (255, 111, 125), body.inflate(-h * .16, -h * .16).clip((0, 0, body.left + h * .22, h)))
    font = pygame.font.SysFont("segoeuisemibold,segoeui", round(h * .42))
    image = font.render("Controller battery low", True, osk.INK)
    surface.blit(image, image.get_rect(midleft=(h * 1.35, h / 2)))


def main():
    os.environ.update(PYGAME_HIDE_SUPPORT_PROMPT="1", SDL_WINDOW_NO_ACTIVATION_WHEN_SHOWN="1")
    import pygame

    user32 = ctypes.windll.user32
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # real pixels
    user32.GetForegroundWindow.restype = wintypes.HWND
    under = user32.GetForegroundWindow()
    screen = osk.screen_of(user32, under)
    if not screen:
        return
    x, y, w, h = place(screen)
    pygame.display.init()
    pygame.font.init()
    surface = pygame.display.set_mode((w, h), pygame.NOFRAME | pygame.HIDDEN)
    window = wintypes.HWND(pygame.display.get_wm_info()["window"])
    # never takes focus, no taskbar button, see-through to clicks
    user32.SetWindowLongW(window, -20, user32.GetWindowLongW(window, -20) | 0x08000000 | 0x80 | 0x80000 | 0x20)
    user32.SetLayeredWindowAttributes(window, 0, 215, 2)  # slightly see-through to the eye too
    ctypes.windll.dwmapi.DwmSetWindowAttribute(window, 33, ctypes.byref(ctypes.c_int(2)), 4)  # rounded corners
    user32.SetWindowPos(window, None, x, y, w, h, 0x4 | 0x10 | 0x40)  # show, without taking focus
    # A full-screen game can be "topmost" too (Cuphead is), and Windows only lets us above it if we sent the last
    # input. So tap virtual key 0xE8, which is unassigned: the game ignores it. Only then, because any input also
    # restarts the PC's idle clock and would put off sleep.
    if user32.GetWindowLongW(under, -20) & 0x8:
        user32.keybd_event(0xE8, 0, 0, 0)
        user32.keybd_event(0xE8, 0, 2, 0)
        time.sleep(.05)
    # from a background process "topmost" is silently ignored unless "not topmost" comes first
    for order in (-2, -1):
        user32.SetWindowPos(window, wintypes.HWND(order), 0, 0, 0, 0, 0x1 | 0x2 | 0x10)
    draw(pygame, surface)
    end = time.monotonic() + SECONDS
    while time.monotonic() < end:
        pygame.event.pump()
        pygame.display.flip()
        time.sleep(.05)


if __name__ == "__main__":
    main()
