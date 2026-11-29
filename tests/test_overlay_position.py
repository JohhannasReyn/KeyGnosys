"""The overlay keeps itself on a connected screen, at startup and at runtime."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QGuiApplication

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

    def make(x: int, y: int, screens: list[QRect]) -> Overlay:
        settings = Settings()
        settings.set("appearance.position", {"x": x, "y": y})
        overlay = Overlay(Registry().load_all(), settings, FakeClient())
        overlay.screens = lambda: (list(screens), PRIMARY)
        made.append(overlay)
        return overlay
    yield make
    for overlay in made:
        for widget in (overlay.window, overlay.bar, overlay.tray,
                       overlay.define.picker):
            widget.hide()
            widget.deleteLater()
        overlay.tray_icon.hide()


def group_rect(overlay: Overlay) -> QRect:
    return overlay.bar.frameGeometry().united(overlay.window.frameGeometry())


def saved(overlay: Overlay) -> tuple[int, int]:
    pos = overlay.settings.get("appearance.position")
    return pos["x"], pos["y"]


def test_saved_position_on_a_missing_monitor_is_moved_on_screen(make_overlay):
    overlay = make_overlay(2193, 1857, [PRIMARY, LEFT])
    overlay.show()
    assert PRIMARY.contains(group_rect(overlay))
    pos = overlay.bar.pos()
    assert saved(overlay) == (pos.x(), pos.y())


def test_visible_saved_position_is_used_unchanged(make_overlay):
    overlay = make_overlay(400, 500, [PRIMARY, LEFT])
    overlay.show()
    assert (overlay.bar.pos().x(), overlay.bar.pos().y()) == (400, 500)


def test_half_off_edge_position_is_pulled_fully_on(make_overlay):
    overlay = make_overlay(1000, 900, [PRIMARY, LEFT])
    overlay.show()
    rect = group_rect(overlay)
    assert PRIMARY.contains(rect)
    assert overlay.bar.pos().x() == 1000


def test_screen_removed_at_runtime_moves_overlay_and_saves(make_overlay, qtbot):
    overlay = make_overlay(-2000, 0, [PRIMARY, LEFT])
    overlay.show()
    assert overlay.bar.pos().x() == -2000

    overlay.screens = lambda: ([PRIMARY], PRIMARY)
    app = QGuiApplication.instance()
    app.screenRemoved.emit(app.primaryScreen())

    qtbot.waitUntil(lambda: PRIMARY.contains(group_rect(overlay)), timeout=1000)
    pos = overlay.bar.pos()
    assert saved(overlay) == (pos.x(), pos.y())


def test_screen_geometry_change_refits(make_overlay, qtbot):
    overlay = make_overlay(3000, 600, [PRIMARY])
    overlay.show()
    shrunk = QRect(0, 0, 1920, 1040)
    overlay.screens = lambda: ([shrunk], shrunk)
    overlay.refit()
    assert shrunk.contains(group_rect(overlay))


def test_summon_moves_overlay_to_the_screen_under_the_pointer(make_overlay):
    overlay = make_overlay(400, 500, [PRIMARY, LEFT])
    overlay.show()
    overlay.pointer = lambda: QPoint(-1000, 0)       # on LEFT

    overlay.summon()

    rect = group_rect(overlay)
    assert LEFT.contains(rect)
    assert rect.center().x() == pytest.approx(LEFT.center().x(), abs=2)
    pos = overlay.bar.pos()
    assert saved(overlay) == (pos.x(), pos.y())


def test_summon_shows_a_hidden_keyboard(make_overlay):
    overlay = make_overlay(400, 500, [PRIMARY, LEFT])
    overlay.show()
    overlay.pointer = lambda: QPoint(100, 100)
    overlay.window.hide()

    overlay.summon()

    assert overlay.window.isVisible()
    assert overlay.settings.get("appearance.overlay_visible") is True


def test_core_summon_request_summons(make_overlay):
    overlay = make_overlay(400, 500, [PRIMARY, LEFT])
    overlay.show()
    overlay.pointer = lambda: QPoint(-1000, 0)

    overlay.client.overlaySummonRequested.emit()

    assert LEFT.contains(group_rect(overlay))


def tray_action(overlay: Overlay, label: str):
    for action in overlay.tray_icon.contextMenu().actions():
        if action.text() == label:
            return action
    raise AssertionError(f"no tray item {label!r}")


def test_tray_menu_lists_its_items(make_overlay):
    overlay = make_overlay(400, 500, [PRIMARY, LEFT])
    overlay.show()
    labels = [a.text() for a in overlay.tray_icon.contextMenu().actions()
              if not a.isSeparator()]
    assert labels == ["Open overlay", "Bring overlay here",
                      "Show or hide keyboard", "Hide tray icon",
                      "Quit KeyGnosys"]


def test_tray_bring_here_moves_the_overlay(make_overlay):
    overlay = make_overlay(400, 500, [PRIMARY, LEFT])
    overlay.show()
    overlay.pointer = lambda: QPoint(-1000, 0)

    tray_action(overlay, "Bring overlay here").trigger()

    assert LEFT.contains(group_rect(overlay))


# -- no gap between bar and keyboard --------------------------------------
# Nothing is painted in a gap, so clicks there would fall through to the
# window behind even with click-through off.

def touches(overlay: Overlay) -> bool:
    bar = overlay.bar.frameGeometry()
    return overlay.window.frameGeometry().top() == bar.bottom() + 1


def test_keyboard_touches_the_bar_when_shown(make_overlay):
    overlay = make_overlay(400, 300, [PRIMARY, LEFT])
    overlay.show()
    assert touches(overlay)


def test_keyboard_touches_the_bar_after_a_drag(make_overlay):
    overlay = make_overlay(400, 300, [PRIMARY, LEFT])
    overlay.show()
    overlay._on_dragged(QPoint(600, 400))
    assert touches(overlay)
