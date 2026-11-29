"""The overlay: a keyboard window and a control bar, moved as one.

Assembles the pieces and owns the wiring between the core client, the app state
and the two windows. Nothing here decides what a key *says* -- that is
``state.AppState`` -- and nothing here paints, which is ``KeyboardView``.
"""

from __future__ import annotations

import time

import shiboken6
from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import (
    QApplication, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from .. import binding_store, paths
from ..coreclient.base import CoreClient
from ..documents import Registry
from ..settings import Settings
from ..state import NOTICE_S, PROTECTION_FLASH_S, AppState
from .control_bar import ControlBar
from .define_mode import DefineMode
from .keyboard_view import KeyboardView
from .notice_tray import NoticeTray
from .placement import default_spot, fit
from .platform import clickthrough
from .theme import ResolvedTheme, system_is_dark
from .tray_icon import TrayIcon

#: Vertical gap between the control bar and the keyboard beneath it.
#: Zero: nothing is painted in a gap, so with click-through off a click
#: there would fall through to the window behind.
DOCK_GAP = 0


class KeyboardWindow(QWidget):
    """Frameless translucent top-level window holding the keyboard view."""

    def __init__(self, state: AppState) -> None:
        super().__init__()
        self.setWindowTitle("KeyGnosys")
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        self.view = KeyboardView(state, self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.view)

    def sizeHint(self):
        return self.view.sizeHint()


class Overlay:
    """Coordinates the two windows, the state, and the core client."""

    def __init__(self, registry: Registry, settings: Settings,
                 client: CoreClient) -> None:
        self.registry = registry
        self.settings = settings
        self.client = client
        self.state = AppState()
        self.state.backend_name = client.name

        self.window = KeyboardWindow(self.state)
        self.bar = ControlBar()
        self.tray = NoticeTray()
        self.define = DefineMode(self)
        #: True while the overlay is closed to the tray: the bar and the
        #: keyboard are hidden but the program, and the core, keep running.
        #: Never saved -- every start opens the overlay.
        self.closed = False
        # Lambdas, so the overlay's methods are looked up at call time.
        self.tray_icon = TrayIcon(on_open=lambda: self.open(),
                                  on_summon=lambda: self.summon(),
                                  on_toggle=lambda: self._on_hide(),
                                  on_hide_icon=lambda: self._hide_tray_icon(),
                                  on_quit=lambda: self._on_quit())

        self._apply_documents()
        self._populate_bar()
        self._connect_bar()
        self._connect_client()

        self.window.view.set_fade_ms(
            int(settings.get("appearance.feedback_fade_ms", 220)))

    # -- setup ------------------------------------------------------------

    def _apply_documents(self) -> None:
        layout_id = self.settings.get("behavior.layout")
        layout = self.registry.layout(layout_id)
        if layout is None:
            # The configured layout is gone (uninstalled, renamed, typo).
            # Falling back beats starting with a blank window.
            layout = next(iter(self.registry.layouts.values()), None)
            if layout is not None:
                self.settings.set("behavior.layout", layout.id)
        self.state.layout = layout

        bindings_id = self.settings.get("behavior.bindings")
        self.state.binding_set = (self.registry.binding_set(bindings_id)
                                  or next(iter(self.registry.bindings.values()),
                                          None))

        self.window.view.set_show_numpad(
            bool(self.settings.get("appearance.show_numpad", True)))
        self.window.view.set_scale(float(self.settings.get("appearance.scale", 1.0)))
        self.window.view.set_layout_doc(layout)
        self.apply_theme()

    def apply_theme(self) -> None:
        theme_id = self.settings.get("appearance.theme", "system")
        theme = self.registry.theme(theme_id, system_is_dark())
        if theme is None:
            return
        resolved = ResolvedTheme.build(
            theme,
            opacity=float(self.settings.get("appearance.opacity", 0.85)),
            accent_override=self.settings.get("appearance.accent"),
        )
        self.window.view.set_theme(resolved)
        self.bar.apply_theme(resolved)
        self.define.picker.apply_theme(resolved)

    def _populate_bar(self) -> None:
        layouts = sorted(
            ((l.id, l.name) for l in self.registry.layouts.values()),
            key=lambda pair: pair[1])
        themes = [("system", "System")] + sorted(
            ((t.id, t.name) for t in self.registry.themes.values()),
            key=lambda pair: pair[1])
        self.bar.populate(layouts, self.settings.get("behavior.layout"),
                          themes, self.settings.get("appearance.theme"))
        self.bar.set_toggles(
            pinned=bool(self.settings.get("window.pinned", True)),
            click_through=bool(self.settings.get("window.click_through", True)),
            opacity=float(self.settings.get("appearance.opacity", 0.85)),
        )
        reason = clickthrough.unavailable_reason()
        if reason:
            self.bar.disable_click_through(reason)
        self._update_status()

    def _update_status(self) -> None:
        limits = self.client.limitations
        if self.client.name == "mock":
            self.bar.set_status(
                "mock input",
                "Running without the native core.\n\n" + "\n".join(
                    f"• {line}" for line in limits))
        elif self.state.connected and (inert := self.state.status_text()):
            self.bar.set_status(*inert)
        elif self.state.connected:
            self.bar.set_status("core connected", "\n".join(limits))
        else:
            self.bar.set_status(
                "core offline",
                f"Waiting for keygnosys-core on {paths.ipc_endpoint()}")

    # -- wiring -----------------------------------------------------------

    def _connect_bar(self) -> None:
        self.bar.pinToggled.connect(self._on_pin)
        self.bar.clickThroughToggled.connect(self._on_click_through)
        self.bar.opacityChanged.connect(self._on_opacity)
        self.bar.layoutChanged.connect(self._on_layout)
        self.bar.themeChanged.connect(self._on_theme)
        self.bar.hideRequested.connect(self._on_hide)
        self.bar.quitRequested.connect(self._on_close_button)
        self.bar.dragged.connect(self._on_dragged)
        self.bar.defineToggled.connect(self.define.set_active)
        self.bar.undoRequested.connect(self.define.undo)
        self.bar.redoRequested.connect(self.define.redo)
        self.bar.exportRequested.connect(self.define.export)
        self.bar.importRequested.connect(self.define.import_)
        self.window.view.keyClicked.connect(self.define.on_key_clicked)
        self.window.view.bindingDropped.connect(self.define.on_binding_dropped)
        self.window.view.fileDropped.connect(self.define.on_file_dropped)

    def _connect_client(self) -> None:
        self.client.keyEvent.connect(self._on_key)
        self.client.modeChanged.connect(self._on_mode)
        self.client.inertChanged.connect(self._on_inert)
        self.client.protectionChanged.connect(self._on_protection)
        self.client.diagnostic.connect(self._on_diagnostic)
        self.client.focusChanged.connect(self._on_focus)
        self.client.windowsChanged.connect(self._on_windows)
        self.client.overlayToggleRequested.connect(self._on_toggle_request)
        self.client.overlaySummonRequested.connect(self.summon)
        self.client.connected.connect(self._on_connected)
        self.client.disconnected.connect(self._on_disconnected)
        self.client.configChanged.connect(self.define.on_config_changed)

    # -- client events ----------------------------------------------------

    def _on_key(self, code: str, key_state: str, _suppressed: bool) -> None:
        if key_state == "repeat":
            return
        self.window.view.note_key_event(code, key_state)
        # A modifier changing swaps the whole legend layer, so the cheap
        # single-key repaint is not enough.
        if code in ("ShiftLeft", "ShiftRight", "ControlLeft", "ControlRight",
                    "AltLeft", "AltRight", "MetaLeft", "MetaRight"):
            self.window.view.update()

    def _on_mode(self, cursor_layer: bool, _latched: bool) -> None:
        self.state.cursor_layer = cursor_layer
        self.window.view.update()

    def _on_inert(self, inert: bool) -> None:
        self.state.inert = inert
        self._update_status()
        self.window.view.update()

    def _on_protection(self, protection: str, reason: str) -> None:
        self.state.protection = protection
        self.state.protection_reason = reason
        self._update_status()
        self.window.view.update()

    def _on_diagnostic(self, payload: dict) -> None:
        now = time.monotonic()
        if self.state.note_blocked(payload, now):
            self.window.view.update()
            # Nothing else may arrive to repaint, so schedule the clearing one.
            QTimer.singleShot(int(PROTECTION_FLASH_S * 1000) + 50,
                              self.window.view.update)
        elif not self.state.note_config_problem(payload, now):
            return
        # Say what went wrong and why, unasked: a tooltip needs a hover,
        # and in click-through mode a click first.
        self.tray.show_notice(self.state.notice, self.window.frameGeometry(), NOTICE_S)

    def show_notice(self, text: str, level: str = "error") -> None:
        """Show `text` in the notice tray under the keyboard, coloured by
        `level`: "success", "warning" or "error"."""
        self.tray.show_notice(text, self.window.frameGeometry(), NOTICE_S,
                              level)

    def reload_binding_set(self, bindings_id: str | None) -> None:
        """Redraw from the map the core now runs: the user copy if it loads,
        else whatever the registry holds under that id."""
        bindings_id = (bindings_id or self.client.bindings_id
                       or self.settings.get("behavior.bindings"))
        try:
            bset = binding_store.load(bindings_id)
        except binding_store.StoreError:
            bset = self.registry.binding_set(bindings_id) or self.state.binding_set
        self.state.binding_set = bset
        self.window.view.update()

    def _on_focus(self, payload: dict) -> None:
        self.state.focus_process = payload.get("process")
        self.state.focus_wm_class = payload.get("wm_class")
        self.state.focus_title = payload.get("title")
        if self.state.update_profile(self.registry):
            self.window.view.update()

    def _on_windows(self, slots: list) -> None:
        self.state.slot_names = {
            int(s["index"]): s.get("title") or s.get("process") or ""
            for s in slots if s.get("index") is not None
        }
        # Slot legends are drawn wherever the cursor layer is shown, which
        # includes define mode.
        if self.state.cursor_layer or self.state.define_mode:
            self.window.view.update()

    def _on_connected(self, payload: dict) -> None:
        self.state.connected = True
        self.state.backend_name = payload.get("backends", {}).get("input", "?")
        self._update_status()
        self.define.on_connected()

    def _on_disconnected(self, _reason: str) -> None:
        self.state.connected = False
        self.state.inert = False
        self.state.protection = "not_applicable"
        self.state.protection_reason = ""
        self.state.flash_until = 0.0
        self.state.notice_until = 0.0
        self.tray.hide()
        self.state.release_all()
        self.window.view.update()
        self._update_status()

    # -- bar actions ------------------------------------------------------

    def _on_pin(self, pinned: bool) -> None:
        self.settings.set("window.pinned", pinned)
        for widget in (self.window, self.bar):
            widget.setWindowFlag(Qt.WindowStaysOnTopHint, pinned)
            widget.show()
        self._reapply_native_flags()
        self.settings.save()

    def _on_click_through(self, enabled: bool) -> None:
        if self.define.active:
            # Define mode holds click-through off; the choice takes effect,
            # and is stored, when it closes.
            self.define.remember_click_through(enabled)
            return
        ok = clickthrough.set_click_through(self.window, enabled)
        if not ok:
            self.bar.disable_click_through(
                clickthrough.unavailable_reason()
                or "Click-through failed on this platform.")
            return
        self.settings.set("window.click_through", enabled)
        self.settings.save()

    def _on_opacity(self, value: float) -> None:
        self.settings.set("appearance.opacity", value)
        self.apply_theme()
        self._save_soon()

    def _on_layout(self, layout_id: str) -> None:
        layout = self.registry.layout(layout_id)
        if layout is None:
            return
        self.settings.set("behavior.layout", layout_id)
        self.state.layout = layout
        self.state.release_all()
        self.window.view.set_layout_doc(layout)
        self.window.adjustSize()
        self._reposition()
        self.settings.save()

    def _on_theme(self, theme_id: str) -> None:
        self.settings.set("appearance.theme", theme_id)
        self.apply_theme()
        self.settings.save()

    def _on_hide(self) -> None:
        visible = not self.window.isVisible()
        if not visible:
            # Ruling R13: the picker belongs to the keyboard; hiding one
            # leaves define mode normally rather than leave it floating.
            self.define.exit()
        self.window.setVisible(visible)
        self.settings.set("appearance.overlay_visible", visible)
        self.settings.save()

    def _on_toggle_request(self) -> None:
        # The overlay.toggle action: when closed to the tray, it opens.
        if self.closed:
            self.open()
        else:
            self._on_hide()

    # -- tray -------------------------------------------------------------

    def _tray_enabled(self) -> bool:
        return (bool(self.settings.get("window.tray_icon", True))
                and QSystemTrayIcon.isSystemTrayAvailable())

    def _update_tray(self) -> None:
        enabled = self._tray_enabled()
        self.tray_icon.setVisible(enabled)
        self.bar.set_close_to_tray(enabled)

    def _on_close_button(self) -> None:
        if self._tray_enabled():
            self.close_to_tray()
        else:
            self._on_quit()

    def close_to_tray(self) -> None:
        """Hide the bar and keyboard; the program keeps running."""
        if self.closed:
            return
        self.define.exit()
        self._save_position()
        self.closed = True
        for widget in (self.bar, self.window, self.tray):
            widget.hide()

    def open(self) -> None:
        """Re-open the overlay where it was, after closing it to the tray."""
        if not self.closed:
            return
        self.closed = False
        self.bar.show()
        if self.settings.get("appearance.overlay_visible", True):
            self.window.show()
        self.refit()
        QTimer.singleShot(0, self._reapply_native_flags)

    def _hide_tray_icon(self) -> None:
        # Hiding the icon while closed would leave no way back.
        self.open()
        self.settings.set("window.tray_icon", False)
        self.settings.save()
        self._update_tray()
        self.show_notice(
            "Tray icon hidden. The close button now quits KeyGnosys. To bring "
            "the icon back, set window.tray_icon to true in settings.json.",
            level="warning")

    def _on_quit(self) -> None:
        self.shutdown()
        QApplication.instance().quit()

    def _on_dragged(self, top_left: QPoint) -> None:
        self.bar.move(top_left)
        self.window.move(top_left.x(),
                         top_left.y() + self.bar.height() + DOCK_GAP)
        self.tray.dock_under(self.window.frameGeometry())
        self.define.follow()
        self._save_soon()

    # -- lifecycle --------------------------------------------------------

    def show(self) -> None:
        self.window.adjustSize()
        self.bar.adjustSize()
        self.bar.show()
        if self.settings.get("appearance.overlay_visible", True):
            self.window.show()
        self._reposition()
        self._watch_screens()
        self._update_tray()

        # Native window flags need a real window handle, so they are applied
        # after show() rather than in the constructor.
        QTimer.singleShot(0, self._reapply_native_flags)

    def _reapply_native_flags(self) -> None:
        clickthrough.set_no_activate(self.window)
        if self.settings.get("window.click_through", True) and not self.define.active:
            if not clickthrough.set_click_through(self.window, True):
                self.bar.disable_click_through(
                    clickthrough.unavailable_reason()
                    or "Click-through is unavailable here.")

    # -- screens ----------------------------------------------------------

    def screens(self) -> tuple[list[QRect], QRect]:
        """Available geometry of every connected screen, and the primary's."""
        primary = QGuiApplication.primaryScreen()
        return ([s.availableGeometry() for s in QGuiApplication.screens()],
                primary.availableGeometry())

    def pointer(self) -> QPoint:
        """Where the mouse pointer is, in global coordinates."""
        return QCursor.pos()

    def summon(self) -> None:
        """Bring the overlay to the bottom centre of the screen under the
        pointer, and show the keyboard if it was hidden.

        The recovery for a monitor that is off but still reports as
        attached: the position check cannot see that, but the user can
        always reach the screen they are looking at.
        """
        self.open()
        rects, primary = self.screens()
        here = self.pointer()
        screen = next((r for r in rects if r.contains(here)), primary)
        if not self.window.isVisible():
            self.window.show()
            self.settings.set("appearance.overlay_visible", True)
        self._place(default_spot(self._group_size(), screen))
        self._save_position()

    def _watch_screens(self) -> None:
        if getattr(self, "_watching_screens", False):
            return
        self._watching_screens = True
        app = QGuiApplication.instance()
        # Deferred: when a screen goes, Qt may still list it, and may move
        # our windows itself, during the signal.
        app.screenAdded.connect(self._on_screen_added)
        app.screenRemoved.connect(self._refit_soon)
        for screen in QGuiApplication.screens():
            screen.availableGeometryChanged.connect(self._refit_soon)

    def _on_screen_added(self, screen) -> None:
        screen.availableGeometryChanged.connect(self._refit_soon)
        self._refit_soon()

    def _refit_soon(self, *_args) -> None:
        QTimer.singleShot(0, self.refit)

    def _group_size(self) -> QSize:
        bar = self.bar.frameGeometry()
        window = self.window.frameGeometry()
        return QSize(max(bar.width(), window.width()),
                     bar.height() + DOCK_GAP + window.height())

    def refit(self) -> None:
        """Pull the overlay back onto a connected screen if it left one."""
        if not shiboken6.isValid(self.bar) or not self.bar.isVisible():
            return
        rects, primary = self.screens()
        current = self.bar.pos()
        top_left = fit(QRect(current, self._group_size()), rects, primary)
        if top_left != current:
            self._place(top_left)
            self._save_position()

    def _reposition(self) -> None:
        rects, primary = self.screens()
        size = self._group_size()
        saved_x = self.settings.get("appearance.position.x")
        saved_y = self.settings.get("appearance.position.y")
        if saved_x is not None and saved_y is not None:
            saved = QPoint(int(saved_x), int(saved_y))
            top_left = fit(QRect(saved, size), rects, primary)
        else:
            saved = None
            top_left = default_spot(size, primary)
        self._place(top_left)
        if saved is not None and top_left != saved:
            self._save_position()

    def _place(self, top_left: QPoint) -> None:
        self.bar.move(top_left)
        self.window.move(top_left.x(),
                         top_left.y() + self.bar.height() + DOCK_GAP)
        self.tray.dock_under(self.window.frameGeometry())
        self.define.follow()

    def _save_soon(self) -> None:
        """Debounce writes so dragging does not hammer the disk."""
        if not hasattr(self, "_save_timer"):
            self._save_timer = QTimer()
            self._save_timer.setSingleShot(True)
            self._save_timer.setInterval(600)
            self._save_timer.timeout.connect(self._save_position)
        self._save_timer.start()

    def _save_position(self) -> None:
        pos = self.bar.pos()
        self.settings.set("appearance.position", {"x": pos.x(), "y": pos.y()})
        self.settings.save()

    def shutdown(self) -> None:
        # Leaving define mode sends any reload still waiting on the debounce.
        self.define.exit()
        self._save_position()
        self.tray_icon.hide()
        self.client.stop()
