"""Keeping the overlay on a connected screen (ui/placement.py)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize

from keygnosys.ui.placement import default_spot, fit

# The operator's setup: primary 3840x1080 at the origin, a second monitor
# above-left of it.
PRIMARY = QRect(0, 0, 3840, 1040)          # available geometry (taskbar off)
LEFT = QRect(-3840, -637, 3840, 1200)
SIZE = QSize(900, 320)


def rect_at(x: int, y: int) -> QRect:
    return QRect(QPoint(x, y), SIZE)


def test_fully_visible_position_is_kept():
    assert fit(rect_at(400, 500), [PRIMARY, LEFT], PRIMARY) == QPoint(400, 500)


def test_position_straddling_two_screens_is_kept():
    # Half on the left monitor, half on the primary, inside both.
    assert fit(rect_at(-450, 100), [PRIMARY, LEFT], PRIMARY) == QPoint(-450, 100)


def test_position_on_a_missing_monitor_goes_to_default_spot():
    # The real report: saved at (2193, 1857) on a monitor now turned off.
    got = fit(rect_at(2193, 1857), [PRIMARY, LEFT], PRIMARY)
    assert got == default_spot(SIZE, PRIMARY)


def test_default_spot_is_bottom_centre_of_primary():
    spot = default_spot(SIZE, PRIMARY)
    assert spot.x() == PRIMARY.center().x() - SIZE.width() // 2
    assert QRect(spot, SIZE).bottom() < PRIMARY.bottom()
    assert PRIMARY.contains(QRect(spot, SIZE))


def test_half_off_the_bottom_edge_is_pulled_fully_on():
    got = fit(rect_at(1000, 900), [PRIMARY, LEFT], PRIMARY)
    assert got == QPoint(1000, PRIMARY.bottom() + 1 - SIZE.height())


def test_half_off_the_right_edge_is_pulled_fully_on():
    got = fit(rect_at(3500, 200), [PRIMARY, LEFT], PRIMARY)
    assert got == QPoint(PRIMARY.right() + 1 - SIZE.width(), 200)


def test_partly_off_goes_to_the_screen_it_overlaps_most():
    # Mostly on the left monitor and hanging off its top edge (the primary
    # starts at y=0, so nothing above y=-637 is a screen).
    got = fit(rect_at(-3000, -800), [PRIMARY, LEFT], PRIMARY)
    assert got == QPoint(-3000, LEFT.top())


def test_group_wider_than_the_screen_aligns_left_edge():
    small = QRect(0, 0, 800, 600)          # SIZE is 900 wide, 320 tall
    got = fit(rect_at(50, 50), [small], small)
    assert got == QPoint(0, 50)


def test_group_larger_than_the_screen_aligns_top_left():
    tiny = QRect(0, 0, 800, 300)
    got = fit(rect_at(50, 50), [tiny], tiny)
    assert got == QPoint(0, 0)


def test_no_screens_at_all_falls_back_to_primary_default():
    assert fit(rect_at(9999, 9999), [], PRIMARY) == default_spot(SIZE, PRIMARY)
