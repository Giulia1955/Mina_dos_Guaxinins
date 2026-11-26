import importlib

import pygame
import pytest


def test_all_package_modules_import_without_opening_a_display(monkeypatch):
    def fail_if_window_is_opened(*_args, **_kwargs):
        pytest.fail("module import attempted to open a display")

    monkeypatch.setattr(pygame.display, "set_mode", fail_if_window_is_opened)

    for module_name in (
        "mina.model",
        "mina.rules",
        "mina.history",
        "mina.renderer",
        "mina.ui",
        "mina.app",
    ):
        module = importlib.import_module(module_name)
        importlib.reload(module)
