# Overlay off-screen position: live check, 2026-11-28, Windows

**Build:** branch `fix/overlay-offscreen`, commit `9797819`. The core is `build/default/core/keygnosys-core.exe`, and the overlay is run as `pythonw -m keygnosys`.

**Method:**
- The operator turned monitors on and off, moved the overlay and closed it.
- The agent started the overlay and read the saved `appearance.position` and the screen list Windows reported, before and after each start.

| Row | Result | Observed |
|-----|--------|----------|
| 12.5 (start, monitor still attached) | Not a test of the fix | The overlay was closed on the far-left monitor, which was then turned off. Windows still listed that monitor as connected, and the saved position (-938, 1969) lay on it, so the overlay started there unchanged. A powered-off monitor that stays attached is not detectable from the screen list. |
| 12.5 (start, monitor disconnected) | Visible, fix not exercised | The overlay was closed on the top monitor, which was then disconnected. Windows made a different monitor primary at (0, 0) and renumbered every screen's coordinates. The saved position (1418, 314) became a valid spot on the new primary. The overlay started visible there, and the position was not changed. Old code would have behaved the same. |
| 12.5 (start, position on no screen) | **PASS** | The agent stopped the overlay, backed up `settings.json` to `settings.json.before-12.5`, and set the saved position to (8000, 8000), which is on no connected screen. (A first try with the original (2193, 1857) was not off-screen: the operator's monitor layout had changed again, and that point was on a live monitor, so the overlay correctly stayed.) On start, the overlay moved to (2056, 1013), the bottom centre of the primary's available area (5120x1392), and saved that position. |
| 12.5 (runtime removal) | Not run | |
| 12.6–12.8 (tray icon, close to tray) | **PASS (operator summary)** | Built in commits `8849b91` and `4724c87`. The operator tried the tray icon on the running build and reported "the tray icon works". The rows were not reported one by one. |

**Open from this session:**
- The operator chose a tray icon and an `overlay.summon` action as the recovery for a monitor that is powered off but still attached (row 12.6). They also chose close to tray (rows 12.7 and 12.8): `window.tray_icon` is on by default, the close button closes to the tray, a left click re-opens the overlay where it was, and every start opens it.
- Row 12.5 at runtime (a monitor removed while the overlay is running) has not been run live. It is covered by `tests/test_overlay_position.py`.
