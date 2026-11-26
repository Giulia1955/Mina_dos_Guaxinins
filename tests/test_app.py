import importlib
from types import SimpleNamespace

import pygame


def test_run_opens_opengl_window_and_quits_on_window_close(monkeypatch):
    display_modes = []
    quit_calls = []
    close_event = pygame.event.Event(pygame.QUIT)

    monkeypatch.setattr(pygame, "init", lambda: None)
    monkeypatch.setattr(
        pygame.display,
        "set_mode",
        lambda size, flags: display_modes.append((size, flags)),
    )
    monkeypatch.setattr(pygame.event, "get", lambda: [close_event])
    monkeypatch.setattr(
        pygame.time,
        "Clock",
        lambda: SimpleNamespace(tick=lambda _fps: None),
    )
    monkeypatch.setattr(pygame, "quit", lambda: quit_calls.append(True))

    app = importlib.import_module("mina.app")
    app.run()

    assert len(display_modes) == 1
    assert display_modes[0][1] & (pygame.OPENGL | pygame.DOUBLEBUF) == (
        pygame.OPENGL | pygame.DOUBLEBUF
    )
    assert quit_calls == [True]
