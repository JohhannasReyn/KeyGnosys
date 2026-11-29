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


# -- click-through on: the bar goes see-through, its controls do not ------

def controls(bar: ControlBar):
    """What must stay clickable while the bar is see-through: without these
    there is no way to turn click-through back off, or to move the overlay."""
    return [bar._grip, bar._layout_box, bar._theme_box, bar._opacity,
            bar._pin, bar._click, bar.define_button, bar._hide, bar._quit]


#: The controls' own border-radius: their corner pixels are excused.
CONTROL_CORNER = 4


def transparent_in(bar: ControlBar, widget) -> int:
    img = bar.grab().toImage().convertToFormat(QImage.Format_ARGB32)
    r = widget.geometry()

    def in_corner(x, y):
        near_x = x < r.left() + CONTROL_CORNER or x > r.right() - CONTROL_CORNER
        near_y = y < r.top() + CONTROL_CORNER or y > r.bottom() - CONTROL_CORNER
        return near_x and near_y

    return sum(1 for y in range(r.top(), r.bottom() + 1)
               for x in range(r.left(), r.right() + 1)
               if not in_corner(x, y) and img.pixelColor(x, y).alpha() == 0)


def empty_spot_alpha(bar: ControlBar) -> int:
    # Inside the left content margin, beside the grip: no control there.
    img = bar.grab().toImage().convertToFormat(QImage.Format_ARGB32)
    return img.pixelColor(CORNER, img.height() // 2).alpha()


def test_click_through_on_makes_the_bar_background_see_through(qtbot):
    bar = make_bar(qtbot, opacity=0.85)
    bar.set_toggles(pinned=True, click_through=True, opacity=0.85)
    assert empty_spot_alpha(bar) == 0


def test_controls_stay_clickable_while_the_bar_is_see_through(qtbot):
    bar = make_bar(qtbot, opacity=0.85)
    bar.set_toggles(pinned=True, click_through=True, opacity=0.85)
    for widget in controls(bar):
        assert transparent_in(bar, widget) == 0, widget


def test_turning_click_through_off_makes_the_bar_solid_again(qtbot):
    bar = make_bar(qtbot, opacity=0.85)
    bar.set_toggles(pinned=True, click_through=True, opacity=0.85)
    bar._click.click()                     # the user turns it off
    assert transparent_pixels(bar) == []


def test_turning_click_through_on_from_the_bar_makes_it_see_through(qtbot):
    bar = make_bar(qtbot, opacity=0.85)
    bar._click.click()
    assert empty_spot_alpha(bar) == 0
