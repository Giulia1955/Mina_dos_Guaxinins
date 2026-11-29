import importlib
from types import SimpleNamespace

import pygame

from mina.ui import UIAction


def test_run_initializes_integrated_loop_and_closes(monkeypatch):
    display_modes = []
    quit_calls = []
    renderer_closed = []
    close_event = pygame.event.Event(pygame.QUIT)

    class FakeRenderer:
        def __init__(self, width, height):
            self.width = width
            self.height = height

        def close(self):
            renderer_closed.append(True)

        def resize(self, width, height, camera):
            return None

        def handle_event(self, event, camera):
            return None

        def render(self, state, camera, selected_cell=None):
            return None

    class FakeUI:
        def __init__(self, width, height):
            self.screen = "menu"
            self.selected_cell = None

        def resize(self, width, height):
            return None

        def handle_event(self, event):
            if event.type == pygame.QUIT:
                return UIAction("quit")
            return None

        def set_reachable_moves(self, moves):
            return None

        def draw(self, renderer, state, history, ranking):
            return None

    monkeypatch.setattr(pygame, "init", lambda: None)
    monkeypatch.setattr(pygame.display, "set_caption", lambda caption: None)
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
    monkeypatch.setattr(pygame.display, "flip", lambda: None)

    app = importlib.import_module("mina.app")
    monkeypatch.setattr(app, "Renderer", FakeRenderer)
    monkeypatch.setattr(app, "UI", FakeUI)

    app.run()

    assert len(display_modes) == 1
    assert display_modes[0][1] & (pygame.OPENGL | pygame.DOUBLEBUF) == (
        pygame.OPENGL | pygame.DOUBLEBUF
    )
    assert renderer_closed == [True]
    assert quit_calls == [True]
