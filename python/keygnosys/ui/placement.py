"""Keeping the overlay on a connected screen.

Pure geometry, no widgets. The saved position can point at a monitor that
is now off or unplugged, so the overlay checks it before using it.

- If the whole group (bar and keyboard) lies on connected screens, it stays
  where it is. Straddling two monitors is allowed.
- If it is partly off, it is pulled fully onto the screen it overlaps most.
- If it is on no screen at all, it goes to the default spot, at the bottom
  centre of the primary screen.

Screens are given as their available geometry, which excludes the taskbar.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize
from PySide6.QtGui import QRegion

#: Margin from the bottom of the screen at the default spot.
SCREEN_MARGIN = 48


def default_spot(size: QSize, primary: QRect) -> QPoint:
    """Top-left that puts a group of ``size`` at bottom centre of ``primary``."""
    x = primary.center().x() - size.width() // 2
    y = primary.bottom() - size.height() - SCREEN_MARGIN
    return QPoint(max(x, primary.left()), max(y, primary.top()))


def fit(group: QRect, screens: list[QRect], primary: QRect) -> QPoint:
    """Return the top-left the group should use so it is fully visible."""
    union = QRegion()
    for screen in screens:
        union = union.united(QRegion(screen))
    if not screens or QRegion(group).subtracted(union).isEmpty():
        if screens:
            return group.topLeft()
        return default_spot(group.size(), primary)

    best, best_area = None, 0
    for screen in screens:
        inter = group.intersected(screen)
        area = inter.width() * inter.height() if inter.isValid() else 0
        if area > best_area:
            best, best_area = screen, area
    if best is None:
        return default_spot(group.size(), primary)
    return _clamp(group, best)


def _clamp(group: QRect, screen: QRect) -> QPoint:
    x = min(max(group.left(), screen.left()),
            screen.right() + 1 - group.width())
    y = min(max(group.top(), screen.top()),
            screen.bottom() + 1 - group.height())
    # Larger than the screen: keep the top-left corner (and the bar) visible.
    return QPoint(max(x, screen.left()), max(y, screen.top()))
