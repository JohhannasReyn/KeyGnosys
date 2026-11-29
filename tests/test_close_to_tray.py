"""Closing the overlay to the tray, and bringing it back (window.tray_icon)."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QSystemTrayIcon

from keygnosys import paths
from keygnosys.documents import Registry
from keygnosys.settings import Settings
from keygnosys.ui.overlay import Overlay
from keygnosys.ui.platform import clickthrough
from test_define_mode import FakeClient

PRIMARY = QRect(0, 0, 3840, 1040)
LEFT = QRect(-3840, -637, 3840, 1200)


@pytest.fixture
def make_overlay(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "user_root", lambda: tmp_path / "user")
    monkeypatch.setattr(clickthrough, "set_click_through", lambda _w, _e: True)
    monkeypatch.setattr(clickthrough, "set_no_activate", lambda _w: True)
    made: list[Overlay] = []

    def make(tray_icon: bool = True) -> Overlay:
        settings = Settings()
        settings.set("appearance.position", {"x": 400, "y": 500})
        settings.set("window.tray_icon", tray_icon)
        overlay = Overlay(Registry().load_all(), settings, FakeClient())
        overlay.screens = lambda: ([PRIMARY, LEFT], PRIMARY)
        overlay.quits = []
        overlay._on_quit = lambda: overlay.quits.append(True)
        made.append(overlay)
        return overlay
    yield make
    for overlay in made:
        for widget in (overlay.window, overlay.bar, overlay.tray,
                       overlay.define.picker):
            widget.hide()
            widget.deleteLater()
        overlay.tray_icon.hide()


def tray_action(overlay: Overlay, label: str):
    for action in overlay.tray_icon.contextMenu().actions():
        if action.text() == label:
            return action
    raise AssertionError(f"no tray item {label!r}")


def close_button(overlay: Overlay) -> None:
    overlay.bar.quitRequested.emit()


def test_tray_icon_is_on_by_default():
    assert Settings().get("window.tray_icon") is True


def test_close_button_closes_to_tray_and_keeps_running(make_overlay):
    overlay = make_overlay()
    overlay.show()

    close_button(overlay)

    assert overlay.closed
    assert not overlay.bar.isVisible()
    assert not overlay.window.isVisible()
    assert overlay.tray_icon.isVisible()
    assert overlay.quits == []


def test_closing_leaves_define_mode(make_overlay):
    overlay = make_overlay()
    overlay.show()
    overlay.bar.define_button.click()
    assert overlay.define.active

    close_button(overlay)

    assert not overlay.define.active
    assert not overlay.define.picker.isVisible()


def test_closing_does_not_change_keyboard_visibility_setting(make_overlay):
    overlay = make_overlay()
    overlay.show()
    close_button(overlay)
    assert overlay.settings.get("appearance.overlay_visible") is True


def test_without_tray_icon_close_button_quits(make_overlay):
    overlay = make_overlay(tray_icon=False)
    overlay.show()

    assert not overlay.tray_icon.isVisible()
    close_button(overlay)

    assert overlay.quits == [True]


def test_tray_click_opens_overlay_where_it_was(make_overlay):
    overlay = make_overlay()
    overlay.show()
    close_button(overlay)

    overlay.tray_icon.activated.emit(QSystemTrayIcon.Trigger)

    assert not overlay.closed
    assert overlay.bar.isVisible() and overlay.window.isVisible()
    assert (overlay.bar.pos().x(), overlay.bar.pos().y()) == (400, 500)


def test_open_overlay_menu_item_opens(make_overlay):
    overlay = make_overlay()
    overlay.show()
    close_button(overlay)

    tray_action(overlay, "Open overlay").trigger()

    assert overlay.bar.isVisible()


def test_reopening_keeps_a_hidden_keyboard_hidden(make_overlay):
    overlay = make_overlay()
    overlay.show()
    overlay._on_hide()                       # ▁ hides only the keyboard
    close_button(overlay)

    overlay.open()

    assert overlay.bar.isVisible()
    assert not overlay.window.isVisible()


def test_summon_while_closed_opens_and_moves(make_overlay):
    overlay = make_overlay()
    overlay.show()
    close_button(overlay)
    overlay.pointer = lambda: QPoint(-1000, 0)

    overlay.summon()

    assert overlay.bar.isVisible() and overlay.window.isVisible()
    assert LEFT.contains(overlay.bar.frameGeometry())


def test_overlay_toggle_while_closed_opens(make_overlay):
    overlay = make_overlay()
    overlay.show()
    close_button(overlay)

    overlay.client.overlayToggleRequested.emit()

    assert overlay.bar.isVisible() and overlay.window.isVisible()


def test_hide_tray_icon_turns_the_setting_off_and_close_then_quits(make_overlay):
    overlay = make_overlay()
    overlay.show()

    tray_action(overlay, "Hide tray icon").trigger()

    assert not overlay.tray_icon.isVisible()
    assert overlay.settings.get("window.tray_icon") is False
    close_button(overlay)
    assert overlay.quits == [True]


def test_hide_tray_icon_while_closed_opens_overlay_first(make_overlay):
    overlay = make_overlay()
    overlay.show()
    close_button(overlay)

    tray_action(overlay, "Hide tray icon").trigger()

    assert overlay.bar.isVisible()


def test_tray_quit_quits(make_overlay):
    overlay = make_overlay()
    overlay.show()
    tray_action(overlay, "Quit KeyGnosys").trigger()
    assert overlay.quits == [True]
