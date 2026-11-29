"""The notification-area icon: a way back to the overlay that always works.

The overlay can end up somewhere the user cannot see, for example on a monitor
that is powered off but still reports as attached. The tray menu reaches it
from any screen.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon


def _icon() -> QIcon:
    """A key cap with a K on it, drawn so no image file is needed."""
    icon = QIcon()
    for size in (16, 20, 24, 32, 48, 64):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        inset = max(1.0, size / 16)
        rect = QRectF(inset, inset, size - 2 * inset, size - 2 * inset)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#2b6cb0"))
        painter.drawRoundedRect(rect, size / 5, size / 5)
        font = QFont()
        font.setBold(True)
        font.setPixelSize(int(size * 0.62))
        painter.setFont(font)
        painter.setPen(QColor("white"))
        painter.drawText(rect, Qt.AlignCenter, "K")
        painter.end()
        icon.addPixmap(pixmap)
    return icon


class TrayIcon(QSystemTrayIcon):
    """The tray icon and its menu. Every item calls back into the overlay."""

    def __init__(self, on_open: Callable[[], None],
                 on_summon: Callable[[], None],
                 on_toggle: Callable[[], None],
                 on_hide_icon: Callable[[], None],
                 on_quit: Callable[[], None]) -> None:
        super().__init__(_icon())
        self.setToolTip("KeyGnosys")
        self._menu = QMenu()
        for label, callback in (("Open overlay", on_open),
                                ("Bring overlay here", on_summon),
                                ("Show or hide keyboard", on_toggle),
                                (None, None),
                                ("Hide tray icon", on_hide_icon),
                                ("Quit KeyGnosys", on_quit)):
            if label is None:
                self._menu.addSeparator()
                continue
            self._menu.addAction(label).triggered.connect(
                lambda _checked=False, cb=callback: cb())
        self.setContextMenu(self._menu)
        # A left click opens the overlay where it was.
        self.activated.connect(self._on_activated)
        self._on_open = on_open

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.Trigger:
            self._on_open()
