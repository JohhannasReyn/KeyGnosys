"""The control bar is solid: no click may fall through it to the app behind.

On Windows a translucent (layered) window passes clicks on fully transparent
pixels to whatever lies beneath, whatever the click-through setting says. So
every pixel of the bar, apart from its rounded corners, must be painted.
"""

from __future__ import annotations

from PySide6.QtGui import QImage

from keygnosys.documents import Registry
from keygnosys.ui.control_bar import ControlBar
from keygnosys.ui.theme import ResolvedTheme

#: Matches the stylesheet's border-radius, so corner pixels are excused.
CORNER = 7


def transparent_pixels(bar: ControlBar) -> list[tuple[int, int]]:
    img = bar.grab().toImage().convertToFormat(QImage.Format_ARGB32)
    w, h = img.width(), img.height()
    return [(x, y)
            for y in range(CORNER, h - CORNER)
            for x in range(CORNER, w - CORNER)
            if img.pixelColor(x, y).alpha() == 0]


def make_bar(qtbot, opacity: float) -> ControlBar:
    bar = ControlBar()
    qtbot.addWidget(bar)
    theme = Registry().load_all().theme("system", True)
    bar.apply_theme(ResolvedTheme.build(theme, opacity=opacity))
    bar.adjustSize()
    bar.show()
    return bar


def test_bar_background_is_painted_under_every_control(qtbot):
    bar = make_bar(qtbot, opacity=0.85)
    assert transparent_pixels(bar) == []


def test_bar_stays_solid_at_lowest_opacity(qtbot):
    bar = make_bar(qtbot, opacity=0.15)
    assert transparent_pixels(bar) == []
