"""The control bar: the one surface that stays clickable.

While click-through is on, the keyboard window passes every mouse event to the
application beneath it -- which would leave the user no way to turn it back off.
The control bar is a separate always-interactive window docked to the keyboard's
top edge, and it is the handle by which the overlay is moved and configured.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QSlider, QStyle, QStyleOption,
    QToolButton, QWidget,
)

from .theme import ResolvedTheme

EXPORT_TIP = "Save this map to a file to share or keep"
IMPORT_TIP = "Replace this map with one from a file (Undo brings it back)"
#: Also the notice when an import is refused for a broken user copy.
RESET_FIRST = "Reset to shipped first."
#: A fill too faint to see that still takes clicks (alpha 0 would not).
HIT = "rgba(0,0,0,1)"


class ControlBar(QWidget):
    """Docked toolbar for the overlay."""

    pinToggled = Signal(bool)
    clickThroughToggled = Signal(bool)
    opacityChanged = Signal(float)
    layoutChanged = Signal(str)
    themeChanged = Signal(str)
    hideRequested = Signal()
    quitRequested = Signal()
    dragged = Signal(QPoint)
    defineToggled = Signal(bool)
    undoRequested = Signal()
    redoRequested = Signal()
    exportRequested = Signal()
    importRequested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._drag_origin: QPoint | None = None

        root = QHBoxLayout(self)
        root.setContentsMargins(8, 5, 8, 5)
        root.setSpacing(6)

        self._grip = QLabel("⠿")
        self._grip.setObjectName("grip")
        self._grip.setToolTip("Drag to move the overlay")
        self._grip.setCursor(Qt.SizeAllCursor)
        root.addWidget(self._grip)

        self._title = QLabel("KeyGnosys")
        self._title.setObjectName("title")
        root.addWidget(self._title)

        root.addWidget(_separator())

        self._layout_box = QComboBox()
        self._layout_box.setToolTip("Keyboard layout")
        self._layout_box.setMinimumWidth(150)
        self._layout_box.currentIndexChanged.connect(self._emit_layout)
        root.addWidget(self._layout_box)

        self._theme_box = QComboBox()
        self._theme_box.setToolTip("Theme")
        self._theme_box.setMinimumWidth(90)
        self._theme_box.currentIndexChanged.connect(self._emit_theme)
        root.addWidget(self._theme_box)

        root.addWidget(_separator())

        self._opacity = QSlider(Qt.Horizontal)
        self._opacity.setToolTip("Opacity")
        self._opacity.setRange(15, 100)
        self._opacity.setFixedWidth(80)
        self._opacity.valueChanged.connect(
            lambda v: self.opacityChanged.emit(v / 100.0))
        root.addWidget(QLabel("◐"))
        root.addWidget(self._opacity)

        root.addWidget(_separator())

        self._pin = _toggle("📌", "Keep the overlay above other windows")
        self._pin.toggled.connect(self.pinToggled)
        root.addWidget(self._pin)

        self._click = _toggle("👆", "Click through the keyboard to the window "
                                    "beneath it. Turn it off to drop a file "
                                    "on the keyboard to import it.")
        self._click.toggled.connect(self.clickThroughToggled)
        self._click.toggled.connect(lambda _on: self.update())
        root.addWidget(self._click)

        self.define_button = _toggle("Define", "Edit what each key does in "
                                               "the cursor layer")
        self.define_button.toggled.connect(self._on_define_toggled)
        root.addWidget(self.define_button)

        self.undo_button = _button("↶", "Undo the last binding edit")
        self.undo_button.clicked.connect(self.undoRequested)
        root.addWidget(self.undo_button)

        self.redo_button = _button("↷", "Redo")
        self.redo_button.clicked.connect(self.redoRequested)
        root.addWidget(self.redo_button)

        self.export_button = _button("Export", EXPORT_TIP)
        self.export_button.clicked.connect(self.exportRequested)
        root.addWidget(self.export_button)

        self.import_button = _button("Import", IMPORT_TIP)
        self.import_button.clicked.connect(self.importRequested)
        root.addWidget(self.import_button)

        self._hide = _button("▁", "Hide the keyboard (the bar stays)")
        self._hide.clicked.connect(self.hideRequested)
        root.addWidget(self._hide)

        self._quit = _button("✕", "Quit KeyGnosys")
        self._quit.clicked.connect(self.quitRequested)
        root.addWidget(self._quit)

        root.addWidget(_separator())

        self.define_indicator = QLabel("● DEFINE MODE")
        self.define_indicator.setObjectName("define")
        root.addWidget(self.define_indicator)

        self._status = QLabel()
        self._status.setObjectName("status")
        root.addWidget(self._status)

        self.set_define_mode(False, False, False)

    # -- population -------------------------------------------------------

    def populate(self, layouts: list[tuple[str, str]], current_layout: str,
                 themes: list[tuple[str, str]], current_theme: str) -> None:
        """Fill the pickers. Ids are stored as item data, names are shown."""
        for box, items, current in (
            (self._layout_box, layouts, current_layout),
            (self._theme_box, themes, current_theme),
        ):
            box.blockSignals(True)
            box.clear()
            for item_id, name in items:
                box.addItem(name, item_id)
            index = box.findData(current)
            box.setCurrentIndex(index if index >= 0 else 0)
            box.blockSignals(False)

    def set_toggles(self, pinned: bool, click_through: bool,
                    opacity: float) -> None:
        for widget, value in ((self._pin, pinned), (self._click, click_through)):
            widget.blockSignals(True)
            widget.setChecked(value)
            widget.blockSignals(False)
        self._opacity.blockSignals(True)
        self._opacity.setValue(int(round(opacity * 100)))
        self._opacity.blockSignals(False)
        self.update()

    def disable_click_through(self, reason: str) -> None:
        """Turn the control off and say why, rather than lying about it."""
        self._click.blockSignals(True)
        self._click.setChecked(False)
        self._click.setEnabled(False)
        self._click.setToolTip(reason)
        self._click.blockSignals(False)
        self.update()

    def set_define_mode(self, on: bool, can_undo: bool, can_redo: bool,
                        can_transfer: bool = True,
                        refusal: str = RESET_FIRST) -> None:
        """Show define mode's controls. There is no separate Done button:
        while define mode is on, the Define toggle reads "Done".

        `can_transfer` is False while the user copy is broken: there is no
        map to export, and nothing may be written over the broken file.
        `refusal` is then the buttons' tooltip."""
        self.define_button.blockSignals(True)
        self.define_button.setChecked(on)
        self.define_button.blockSignals(False)
        self.define_button.setText("Done" if on else "Define")
        for button, enabled in ((self.undo_button, can_undo),
                                (self.redo_button, can_redo),
                                (self.export_button, can_transfer),
                                (self.import_button, can_transfer)):
            button.setVisible(on)
            button.setEnabled(enabled)
        for button, tip in ((self.export_button, EXPORT_TIP),
                            (self.import_button, IMPORT_TIP)):
            button.setToolTip(tip if can_transfer else refusal)
        self.define_indicator.setVisible(on)
        self.adjustSize()

    def set_status(self, text: str, tooltip: str = "") -> None:
        self._status.setText(text)
        self._status.setToolTip(tooltip)

    def apply_theme(self, theme: ResolvedTheme) -> None:
        bar = theme.bar_surface
        text = theme.bar_text
        border = theme.bar_border
        accent = theme.accent
        self.setStyleSheet(f"""
            ControlBar {{
                background: rgba({bar.red()},{bar.green()},{bar.blue()},{bar.alpha()});
                border: 1px solid {border.name()};
                border-radius: 7px;
            }}
            QLabel {{ color: {text.name()}; font-size: 11px; }}
            QLabel#title {{ font-weight: 600; }}
            QLabel#define {{ color: #FFB020; font-weight: 700; }}
            QLabel#status {{ color: {theme.key_text_dim.name()}; font-size: 10px; }}
            QLabel#grip, QSlider {{ background: {HIT}; }}
            QToolButton {{
                color: {text.name()};
                background: {HIT};
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 2px 5px;
                font-size: 12px;
            }}
            QToolButton:hover {{ border-color: {border.name()}; }}
            QToolButton:checked {{
                background: {accent.name()};
                color: {theme.accent_text.name()};
            }}
            QToolButton:disabled {{ color: {theme.key_sub_text.name()}; }}
            QComboBox {{
                color: {text.name()};
                background: {theme.key_face_alt.name()};
                border: 1px solid {border.name()};
                border-radius: 4px;
                padding: 2px 6px;
                font-size: 11px;
            }}
            QComboBox QAbstractItemView {{
                color: {text.name()};
                background: {theme.key_face.name()};
                selection-background-color: {accent.name()};
            }}
            QSlider::groove:horizontal {{
                height: 3px; background: {border.name()}; border-radius: 2px;
            }}
            QSlider::handle:horizontal {{
                width: 10px; margin: -4px 0;
                background: {accent.name()}; border-radius: 5px;
            }}
        """)

    def see_through(self) -> bool:
        """While click-through is on, the bar's background is not painted."""
        return self._click.isChecked()

    def paintEvent(self, event) -> None:
        # Windows sends clicks on fully transparent pixels of this layered
        # window straight through to the window behind. So with
        # click-through on, the background is left unpainted and clicks
        # between the controls pass through; the controls themselves carry
        # a near-invisible fill (HIT) and stay clickable, so click-through
        # can always be turned back off. With it off, the panel is painted
        # and nothing passes. (The stylesheet's ControlBar background is not
        # painted on its own: WA_TranslucentBackground implies
        # WA_NoSystemBackground.)
        if self.see_through():
            return
        option = QStyleOption()
        option.initFrom(self)
        painter = QPainter(self)
        self.style().drawPrimitive(QStyle.PE_Widget, option, painter, self)

    # -- dragging ---------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.dragged.emit(event.globalPosition().toPoint() - self._drag_origin)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_origin = None
        super().mouseReleaseEvent(event)

    # -- signal plumbing --------------------------------------------------

    def set_close_to_tray(self, to_tray: bool) -> None:
        """The close button closes to the tray when the icon is on, else quits."""
        self._quit.setToolTip(
            "Close to the tray (KeyGnosys keeps running; Quit is in the "
            "tray menu)" if to_tray else "Quit KeyGnosys")

    def _on_define_toggled(self, on: bool) -> None:
        self.define_button.setText("Done" if on else "Define")
        self.defineToggled.emit(on)

    def _emit_layout(self, index: int) -> None:
        data = self._layout_box.itemData(index)
        if data:
            self.layoutChanged.emit(str(data))

    def _emit_theme(self, index: int) -> None:
        data = self._theme_box.itemData(index)
        if data:
            self.themeChanged.emit(str(data))


def _toggle(text: str, tooltip: str) -> QToolButton:
    button = _button(text, tooltip)
    button.setCheckable(True)
    return button


def _button(text: str, tooltip: str) -> QToolButton:
    button = QToolButton()
    button.setText(text)
    button.setToolTip(tooltip)
    button.setFocusPolicy(Qt.NoFocus)
    return button


def _separator() -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.VLine)
    line.setFixedWidth(1)
    return line
