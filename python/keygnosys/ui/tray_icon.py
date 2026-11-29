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
    """Tray icon with Bring overlay here, Show or hide keyboard, and Quit."""

    def __init__(self, on_summon: Callable[[], None],
                 on_toggle: Callable[[], None],
                 on_quit: Callable[[], None]) -> None:
        super().__init__(_icon())
        self.setToolTip("KeyGnosys")
        self._menu = QMenu()
        self._menu.addAction("Bring overlay here").triggered.connect(
            lambda _checked=False: on_summon())
        self._menu.addAction("Show or hide keyboard").triggered.connect(
            lambda _checked=False: on_toggle())
        self._menu.addSeparator()
        self._menu.addAction("Quit KeyGnosys").triggered.connect(
            lambda _checked=False: on_quit())
        self.setContextMenu(self._menu)
        # A left click is the quickest way back.
        self.activated.connect(self._on_activated)
        self._on_summon = on_summon

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.Trigger:
            self._on_summon()
