# Manual test matrix

Some things cannot be meaningfully automated without a real display and real
hardware, and pretending otherwise produces tests that pass while the product is
broken (SPEC [§13](SPEC.md#13-testing-strategy)). This is the matrix for those.

**Scope: the Windows backend (M3).** The Linux/X11 rows arrive with M4.

## How to use this

Every row is a procedure and an expected result. A row is **PASS** only when the
expected result was observed on real hardware; anything else is FAIL or
NOT RUN. There is no "probably fine".

Run the whole matrix before a release, and the rows touching the area you
changed before a merge.

Record results in a copy, not in this file — this file is the matrix, not the
log.

> **Validate an observer before believing a negative from it.** A zero-event
> result proves the system under test is inactive only if the observer is known
> to be working. During M3 validation a capture client received its first line
> and then went deaf while its process stayed alive, and it produced five
> convincing false negatives before anyone doubted the instrument rather than
> the product. Trigger a signal you know should appear, confirm the observer
> reports it, and only then trust a zero. `kgn_hook_smoke` is the preferred
> pre-check for the input path: it answers "is the hook receiving anything at
> all?" in twelve seconds, against the real backend. **The operator launches
> it locally, after reading the brief**, never a remote or assistant session
> relaying the start through chat; a timeout with no key pressed is
> inconclusive, not a FAIL. The instruments themselves
> live in [`tools/manual/`](../tools/manual/), with the method rules that
> produced them.

### Setup

```sh
cmake --preset default
cmake --build --preset default
PATH=/c/msys64/ucrt64/bin:$PATH ./build/default/core/keygnosys-core.exe
```

> **The `PATH=` prefix is not optional under MSYS2/Git Bash.** `keygnosys-core`
> is linked against UCRT64. If another MinGW `bin` directory (typically
> `/mingw64/bin`) precedes the UCRT64 one, the process loads that toolchain's
> msvcrt-based `libstdc++-6` / `libgcc_s_seh-1` / `libwinpthread-1` and crashes
> on startup before printing its banner. The optimized build dies reliably; the
> `debug` build survives the mismatch, which makes the failure look like a
> product defect rather than a DLL-resolution one. Launching from PowerShell or
> Explorer is unaffected.

Run **unelevated** unless a row says otherwise.

> **Safety — the emergency exit must not require typing.**
>
> While the cursor layer is engaged the core swallows every unbound
> non-modifier key, so **you cannot type `taskkill`, and `Ctrl+C` does not
> reach a console** — `Ctrl` is forwarded as a modifier but the letter is not.
> Any recovery route that depends on typing is unusable in exactly the state
> that needs it. Before running any row past section 1, have these ready, in
> this order:
>
> 1. **`Ctrl+Alt+Del` → Task Manager → End task.** Windows guarantees the
>    Secure Attention Sequence cannot be intercepted (row 8.3 documents this as
>    a limitation; here it is the safety net). Mouse-only, and it depends on
>    nothing in this codebase.
> 2. **[`tools/manual/panic.ps1`](../tools/manual/panic.ps1), as a desktop
>    shortcut** so it runs without typing: it kills `keygnosys-core`, then
>    force-releases every modifier — both sides — and all three mouse buttons.
>    Killing the process removes the hook so physical keys work again, but it
>    does **not** undo a `SendInput` key-down that never received its up; only
>    the second step does. Create the shortcut with the command in
>    [`tools/manual/README.md`](../tools/manual/README.md).
> 3. **`release_all` over IPC** from an already-connected client. SPEC §5.4
>    makes its reply mean *applied*, not merely accepted.
>
> `Escape` (bound to `layer.release`) is the *normal* in-layer exit, not an
> emergency one — it depends on the engine being healthy, which is the thing
> under test.
>
> Rows marked ⚠ can leave a key or a mouse button held down if the code under
> test is broken — that is what they exist to detect. Logging out clears any
> stuck modifier.

---

## 1. Ordinary input is unaffected

| # | Procedure | Expected |
|---|---|---|
| 1.1 | With the core running and the layer **off**, type a paragraph of ordinary prose in a text editor. | Every character appears, in order, at normal typing latency. No dropped or doubled characters. |
| 1.2 | Hold `a` for three seconds. | The character autorepeats at the system repeat rate, exactly as it does with the core stopped. |
| 1.3 | Hold `Shift` and type letters. | Capitals. The shift is not swallowed or duplicated. |
| 1.4 | Type in an application using an IME (e.g. Microsoft Pinyin). | Composition works normally. The candidate window appears and commits. |
| 1.5 | Use `Ctrl+C` / `Ctrl+V` in Explorer, and `Alt+Tab`. | Normal behaviour. |
| 1.6 | In a game or application that distinguishes injected input, type normally. | Input is accepted as physical. (This is the property native passthrough exists to preserve; re-injecting everything would break it.) |
| 1.7 | Press a key the layout does not name — a vendor macro key, a media key. | It works normally. An unrecognised key is passed through, never swallowed. |

## 2. CapsLock and the activation modes

| # | Procedure | Expected |
|---|---|---|
| 2.1 | Default (`hybrid`). Tap `CapsLock`. | The layer latches ON. The overlay shows cursor mode. No CapsLock LED change, no capitals. |
| 2.2 | Tap `CapsLock` again. | The layer latches OFF. |
| 2.3 | Hold `CapsLock` for a second, release. | The layer is engaged only while held. |
| 2.4 | `set_activation_mode` to `toggle`. Tap, then hold-and-release `CapsLock`. | Tap toggles. Release does nothing. |
| 2.5 | `set_activation_mode` to `hold`. Tap `CapsLock`. | The layer engages on press and drops on release; a tap leaves it off. |
| 2.6 | Hold `Shift`, press `CapsLock`, release both. | **Real CapsLock** — the LED changes and subsequent letters are capitals. The layer is not engaged. |
| 2.7 | ⚠ Engage the layer, hold a movement key, and press `CapsLock` to leave. | The pointer stops. No key or button remains held. |
| 2.8 | Press `CapsLock` twice in quick succession. | The layer toggles **twice** — once per press. There is no debounce, by design. |

## 3. Layer entry

| # | Procedure | Expected |
|---|---|---|
| 3.1 | With the layer off, type `h`, `j`, `k`, `l` quickly, and hold `J` for a second. Then press `J` and, while it is down, press `CapsLock`. | Letters appear instantly and autorepeat normally; no key waits on CapsLock. In the last step `j` is typed, then the layer engages, and `J`'s release reaches the OS (no stuck key). |

## 4. Pointer motion

| # | Procedure | Expected |
|---|---|---|
| 4.1 | Engage the layer, tap a direction key once. | The pointer moves a small, precise amount — a nudge, not a jump. |
| 4.2 | Hold the direction key. | The pointer accelerates smoothly to its maximum, then holds that speed. |
| 4.3 | Hold two perpendicular directions. | The pointer travels diagonally at the **same speed** as a cardinal direction, not √2 times faster. |
| 4.4 | While moving right, add left without releasing right. | Motion stops. Release right: motion resumes leftward, without a ramp restart. |
| 4.5 | Hold the precision modifier while moving. | Motion slows to the precision factor and stays controllable. |
| 4.6 | Tap a direction key twenty times slowly. | The pointer moves each time. It never sticks — fractional accumulation must survive between taps. |
| 4.7 | Cross all monitors left to right on one continuous hold. | Smooth, no stutter, no jump at monitor boundaries. |

## 5. Buttons and scrolling

| # | Procedure | Expected |
|---|---|---|
| 5.1 | Click, right-click and middle-click over a target. | The expected menus and selections. |
| 5.2 | Hold the click key over a text selection and move the pointer. | Text selects — click-and-hold works as a drag. |
| 5.3 | Double-click over a word. | The word is selected. Two pairs land within the OS double-click interval. |
| 5.4 | ⚠ Engage drag lock, move a file across a folder, engage again. | The file drags and drops. The button goes down on the first press and up **on the second press** — not earlier, not on a later key. |
| 5.5 | ⚠ Engage drag lock, then leave the layer without disengaging it. | The button is released **as part of the layer exit** (SPEC §7.2): in the core's stream no key press lies between the `mode` cursor→normal transition and `drag_lock {active:false}`, and an independent mouse hook confirms that release as a real injected button-up aligned with it. Nothing stays held. |

> **Rows 5.4 and 5.5 are judged on timing, not balance.** A net down count of
> zero passed on the real 5.5 failure: the button came up 9.2 s after the layer
> was left, on an unrelated keypress. Judge them with
> [`tools/manual/analyse_drag.py`](../tools/manual/analyse_drag.py), which
> correlates the core's `record.py` stream with `observe_mouse.ps1`, aligns the
> two clocks from the session's own lock/unlock pairs, and uses their measured
> spread as the only tolerance. Run one lock/unlock cycle inside the layer
> before the 5.5 gesture, or the alignment cannot be established. Balance is
> reported as a secondary check only.
| 5.6 | With left-click bound to two keys, hold one and tap the other. | The button does not double-press, and does not lift while the first key is still held. |
| 5.7 | Scroll up and down, then left and right. | Content scrolls the expected way, with its own ramp. |
| 5.8 | Press the page-scroll key. | About a screenful per press. |

## 6. Warp across a multi-monitor virtual desktop

Needs at least two monitors. **A monitor positioned left of or above the primary
is the case that matters** — it has negative virtual-desktop coordinates, which
primary-only normalisation cannot express at all.

| # | Procedure | Expected |
|---|---|---|
| 6.1 | Warp to each of the nine grid cells with the pointer on the **primary** monitor. | The pointer lands in the right ninth of that monitor. |
| 6.2 | Move the pointer to a **secondary** monitor and repeat. | The grid is over the monitor the pointer is on, not the primary. |
| 6.3 | Repeat with the pointer on a monitor whose x or y is **negative**. | Correct placement. This is the row that catches the classic bug. |
| 6.4 | Warp to each of the five corners on each monitor. | The pointer lands on that monitor's corner, not one pixel onto the neighbour. |
| 6.5 | Warp `monitor next` repeatedly. | The pointer visits every monitor in index order and wraps. |
| 6.6 | Change the display arrangement in Windows Settings while the core runs, then warp. | Warp uses the new topology. A `monitors` event was emitted. |
| 6.7 | Set two monitors to different scaling (e.g. 100% and 150%) and warp between them. | The pointer lands where expected on both. |

## 7. Window management

| # | Procedure | Expected |
|---|---|---|
| 7.1 | Open several windows and read the slot list from `get_state`. | Each real window has a stable index. |
| 7.2 | Close a middle window and re-read. | The remaining windows **keep their indices**. The freed slot is empty. |
| 7.3 | Open a new window. | It takes the lowest free index. |
| 7.4 | Open more than nine windows. | The tenth and beyond appear with `index: null`. No existing slot moves. |
| 7.5 | Open a UWP application (Settings, Calculator), then close it to the tray or switch away. | No invisible ghost window appears in the slot list. This is what the cloaked check is for. |
| 7.6 | Press the slot key for a window on another monitor. | That window is focused. |
| 7.7 | Cycle focus forward and back. | Focus follows **slot order**, not recency. |
| 7.8 | Focus a monitor. | The topmost window there is focused and the pointer follows. |
| 7.9 | Move a normal window to another monitor. | It arrives at the same relative position, correctly scaled. |
| 7.10 | Maximise a window, then move it to another monitor. | It arrives maximised on the target, not restored and not half off-screen. |
| 7.11 | Repeat 7.9 and 7.10 between monitors of **different DPI**. | The window keeps its apparent size. |

## 8. Documented limitations — these must behave as specified, not be "fixed"

| # | Procedure | Expected |
|---|---|---|
| 8.1 | Focus an elevated window (an admin Command Prompt) and engage the layer. | Interception is **inert** while that window has focus. The UI says why. Nothing crashes, nothing is stranded. |
| 8.2 | Move focus back to an ordinary window. | The layer works again immediately. |
| 8.3 | Press `Ctrl+Alt+Del`. | The secure screen appears normally. The core does not intercept it. **This is correct**, not a defect. |
| 8.4 | Press `Fn` on a laptop keyboard. | Nothing is reported and nothing is bindable. The overlay draws it but never highlights it. |
| 8.5 | Read `hello.limitations` from a connected client. | Both the elevated-window and the Ctrl+Alt+Del limitations are listed verbatim. |

## 9. Hook overrun behaviour, and a platform limitation

The earlier version of this section required the core to notice being unhooked
and re-install itself. That is not implementable: Microsoft documents that a
hook overrunning `LowLevelHooksTimeout` "is silently removed without being
called" and that "there is no way for the application to know whether the hook
is removed". A row cannot demand a branch the platform makes unobservable, so
what is testable is separated from what is only recordable.

| # | Procedure | Expected |
|---|---|---|
| 9.1 | Load the machine heavily (a full build, a large export) and keep typing with the layer engaged for a minute. | The process stays alive and the desktop stays usable. **If interception continues**, record PASS for survival on this build. **If interception stops**, record it as the observed limitation and stop — do not record a failure of automatic recovery, because no automatic recovery is claimed. |
| 9.2 | Not an executable row: **record the platform limitation.** Confirm `hello.limitations` carries the entry stating that Windows may silently remove an overlong low-level hook and offers no supported liveness query. | The limitation is present and worded as a platform constraint, not as a defect. |
| 9.3 | ⚠ If interception ever does stop mid-session, check immediately that no key or mouse button is stuck. | Nothing stranded. A hook that stops being called cannot strand anything by itself — the OS never saw a suppressed press — but this is the row that would catch it if it did. |

> **On deliberately inducing the condition.** A controlled attempt on Windows 11
> build 26200 did not reproduce silent removal: deliberate callback overruns of
> 2500 ms and 6500 ms both left the hook receiving every event that a
> never-blocking control hook in the same process received, and
> `UnhookWindowsHookEx` afterwards succeeded normally. That is an observation
> about one build and environment, not a general claim about Windows. Lowering
> `LowLevelHooksTimeout` is a deeper probe that needs a sign-out or restart and
> the original value restored afterwards; it is deliberately not part of the
> routine matrix.

## 10. Shutdown, disable and reload safety ⚠

Every row here is a P7 test. A failure leaves a key or a button held.

| # | Procedure | Expected |
|---|---|---|
| 10.1 | Engage the layer, hold a movement key and a click key, then `Ctrl+C` the core. | The core exits cleanly. Pointer stops. Button is up. No modifier stuck. |
| 10.2 | Same, but kill the process with `taskkill /F`. | The physical keys are still physically held by you; releasing them behaves normally. Nothing is stuck after release. |
| 10.3 | Hold a movement key and send `set_enabled(false)`. | Motion stops immediately and everything held is released. |
| 10.4 | Re-enable and use the layer. | It works, with no leftover state from before. |
| 10.5 | Hold an action key and send `reload_config`. | The action is released. No stuck button. |
| 10.6 | Hold an action key and send `set_bindings` for a document that does not bind it. | The action is released rather than left held by a binding that no longer exists. |
| 10.7 | Hold several keys and send `release_all`. | Everything lifts. The reply is `ok`. |
| 10.8 | Engage the layer, hold a key, and disconnect the overlay client abruptly. | The core keeps working. Nothing is stranded, and nothing is released: held keys, buttons and a drag lock stay exactly as they were (§15.11). |
| 10.9 | After every row in this section, check the modifier state (open an on-screen keyboard). | No modifier is stuck down. |
| 10.10 | Engage a left drag lock, then close the core by every clean path (`Ctrl+C` substitute, console close, Windows Terminal close). | The button is released by the core's own unwind. The guardian sends no Up, Windows reports the button up, and the guardian exits 0. |
| 10.11 | Engage a left drag lock, then `taskkill /F` the core. | Windows reports the button up within the 1 s retry window, with no rescue click. |
| 10.12 | As 10.11 but `taskkill /T /F`. | The guardian survives the tree kill (its parent is not the core) and releases the button. |
| 10.13 | Start the core detached (`Start-Process -WindowStyle Hidden`), engage a drag lock, End task in Task Manager. | The button is released. |
| 10.14 | Start the core in a console, engage a drag lock, End task in Task Manager. | The in-process O-3 path releases it. The guardian finds nothing to lift. |
| 10.15 | Engage a drag lock, then kill the guardian only. | The core reports `unprotected` (`guardian_lost`) in a `output.unprotected` diagnostic and in `get_state`. The engaged lock stays engaged. A new engage is refused with one `button.drag_lock_refused`. The guardian is restarted (backoff 1 s, 5 s, 30 s) and `output.protected` follows. |
| 10.16 | After 10.15, wait for the restart. | A guardian reattaches to the same journal. State returns to `protected`, and drag lock engages again. |
| 10.17 | Start a guardian with a stale identity (core restarted) or a wrong one (bad nonce, bad pid). | The guardian refuses: exit 3, a line in `%LOCALAPPDATA%\KeyGnosys\logs\guardian.log`, and nothing injected. On the core side it surfaces as `attach_timeout` for the wrong-identity case; a stale identity (restarted core) never reaches a live core, so there is nothing to report on that side. |
| 10.18 | Hold a left drag lock and a right click, then `taskkill /F` the core. | Each button is released exactly once. |
| 10.19 | `kgn_guardian_fault --button left\|right\|middle --die before-down\|after-down\|held\|before-up\|after-up` for each death point (operator-run). | Per the design's §7: a button the core never held is left alone, and a held one is lifted. |
| 10.20 | Release one of two held buttons cleanly, then kill the core. | Only the remaining button is released. |
| 10.21 | Start the core with the guardian binary missing or breakaway denied. | `hello.limitations` begins "Crash-release guardian unavailable (<reason>):" and `protection` is `unprotected`. Drag lock is refused with `button.drag_lock_refused`; clicks and click-and-hold still work. The operator-runnable case is the missing binary (`spawn_failed`); `breakaway_denied` needs a job with `KILL_ON_JOB_CLOSE` and cannot be reproduced from ordinary hosts. |
| 10.22 | Start the core from Windows Terminal, plain conhost, the VS Code terminal, and detached (`Start-Process -WindowStyle Hidden`). | All four are `protected`. The first three are not in a job (spawn ladder step 1; measured 2026-11-25, `docs/manual-test-logs/2026-08-30-m3-windows.md`, entry "2026-11-25 — Guardian measurements M1 and M2"). The detached host is in a job with `LimitFlags` 0x0 (breakaway refused, no `KILL_ON_JOB_CLOSE`), so it takes ladder step 2. `breakaway_denied` is reached only in a job that has `KILL_ON_JOB_CLOSE`. |
| 10.23 | Swap the mouse buttons in Windows settings, engage a left drag lock, then `taskkill /F` the core. | The same virtual key the core sent is checked and lifted. The button ends up. |
| 10.24 | Overlay: reproduce `unprotected` (10.15), then try to engage a drag lock. | While unprotected the overlay shows "Unprotected — drag lock off" with the reason in the tooltip. A refused toggle turns the plate red for 2 s, and a red notice strip slides out under the keyboard for 4 s reading "Drag lock refused — crash-release guardian unavailable (<reason>)", without a hover or click. The inert banner takes precedence. `protected` and `not_applicable` show nothing. |

> **How to run these rows.** Both hands are busy holding keys, so every command
> in this section is fired by
> [`tools/manual/delayed.ps1`](../tools/manual/delayed.ps1), which the operator
> launches before taking up the hold. Two consequences for 10.1:
>
> - **Keyboard `Ctrl+C` cannot be executed as written** — while the layer is
>   engaged `C` is swallowed. Deliver the same console event instead
>   (`-Do ctrl-c-core`), with the core as the **only** process on its console: a
>   shell wrapper receives the event too and can terminate the core mid-unwind.
>   Log it as a substitution.
> - **Closing the console window is not equivalent.** `CTRL_CLOSE_EVENT` reaches
>   the same handler, but Windows ends the process as soon as the handler
>   returns, so the unwind is not given time to run (M3 log, finding O-3).

## 11. IPC and clients

| # | Procedure | Expected |
|---|---|---|
| 11.1 | Start the core, then start the overlay. | The overlay connects and reports the real backend names, not "mock". |
| 11.2 | Connect a second client while the first is connected. | Both receive events. Neither starves. |
| 11.3 | Start a second `keygnosys-core`. | It refuses with exit code 3 and names the condition. The first is undisturbed. |
| 11.4 | Stop the core with a client attached. | The client receives `shutdown` with a reason and reconnects cleanly when the core returns. |
| 11.5 | Connect a client that stops reading and keeps sending commands. | The core does not block. No keystroke is delayed. The client is eventually disconnected rather than growing the core's memory. |
| 11.6 | Watch the `key` event stream while typing. | Exactly one event per physical key event. **No duplicates**, and none for keys the core synthesised. |
| 11.8 | Watch `mode` and `modifiers` while engaging the layer with Shift held. | Both reflect reality. The `key` event for `CapsLock` precedes the `mode` change it caused. |
| 11.9 | Confirm no `key` event ever contains a character. | Only positional codes (SPEC §12.4). |

## 12. Overlay integration

| # | Procedure | Expected |
|---|---|---|
| 12.1 | Run the overlay against the live core and type. | Keys light up as pressed, including suppressed ones. |
| 12.2 | Engage the layer. | Legends change to the cursor layer. |
| 12.3 | Trigger the `overlay.toggle` action. | The overlay shows or hides. |
| 12.4 | Move a window between monitors and watch the overlay. | The slot list updates within about 250 ms, and not more often than that. |
| 12.5 | Drag the overlay onto a second monitor, quit it, turn that monitor off (or unplug it), and start the overlay again. Then, with the overlay running on the second monitor, turn that monitor off. | Both times the overlay appears fully visible: on the primary screen's bottom centre if it was wholly on the lost monitor, or pulled fully onto the screen it overlapped most. `appearance.position` in `%APPDATA%\KeyGnosys\settings.json` is updated to the new spot. |
| 12.6 | Put the overlay on a monitor, then turn that monitor off in a way Windows still lists it as attached (the overlay stays there). From another screen, click the KeyGnosys tray icon; then try **Bring overlay here** from its menu, and an `overlay.summon` key in the layer. | Each brings the overlay to the bottom centre of the screen under the pointer, fully visible, with the keyboard shown. The new position is saved. |
| 12.7 | With the tray icon on (the default), press ✕ on the control bar. Engage the layer and move the pointer. Then left-click the tray icon. | ✕ hides the bar and keyboard, and the tray icon stays. The cursor layer still works while it is closed. The click re-opens the overlay where it was. |
| 12.8 | From the tray menu choose **Hide tray icon**, then press ✕. Set `window.tray_icon` back to `true` in `%APPDATA%\KeyGnosys\settings.json` and start the overlay. | The icon goes, and a yellow notice says how to bring it back. ✕ then quits. After the restart, the icon is back. |
| 12.9 | Put a window with clickable content (a text editor, a desktop icon) directly behind the control bar. Turn click-through **on**, then click empty parts of the bar (between its buttons). Then click the buttons themselves, including the middle of **👆** and **Define**. Turn click-through **off** and click the same empty parts, and inside **Import** (in define mode). | On: the bar's background is see-through; the empty-part clicks reach the window behind; every button still works and nothing behind it reacts to a button click. Off: the bar shows a solid rounded panel and nothing behind it reacts to any click; **Import** opens only the file dialog. |
| 12.10 | With click-through **off** and something clickable behind the overlay, click along the seam where the bar meets the keyboard, and drag the overlay somewhere else and click the seam again. | The bar sits directly on the keyboard with no gap. Nothing behind reacts to a click on the seam. |

## 13. Define mode

| # | Procedure | Expected |
|---|---|---|
| 13.1 | Enter define mode (**Define** on the control bar), reassign `D` to Right click, engage the layer, and press `D`. | The right click happens. |
| 13.2 | Repeat 13.1, but first clear `Space`: the shipped map also puts Left click there, and a command still bound elsewhere is not displaced (SPEC §10.2.2). Then look under **Unassigned** in the picker. | The displaced Left click appears under Unassigned as "was on D". |
| 13.3 | Press Undo on the control bar. | `D` returns to Left click, live: the next press of `D` in the layer left-clicks. |
| 13.4 | With the core stopped, make an edit, then start the core. | The edit applies. |
| 13.5 | Hand-break the user file (`%APPDATA%\KeyGnosys\bindings\default.json`), then enter define mode. Use **Reset to shipped**. | Entering define mode says the file has an error, and **Reset to shipped** is highlighted yellow. Reset moves it aside to `default.broken-<unix_ts>.json`; it is not deleted. |

## 14. Export and import

| # | Procedure | Expected |
|---|---|---|
| 14.1 | Enter define mode and **Export** the map to a file. Change one key, then **Import** the exported file. | The preview lists that one key. After **Import**, the key is back as it was. |
| 14.2 | Export, then hand-add `"F7": {"action": "window.snap"}` to the file's `bindings` and import it. | The preview lists `F7` under "Kept but not usable in this version". After importing, the user copy still holds the `F7` entry. |
| 14.3 | Import a map that changes some keys, then press **Undo** on the control bar. | The previous map is live again: the next press in the layer does what it did before the import. |
| 14.4 | Truncate an exported file (cut it off mid-way) and import it. | The import is refused with a reason ("Not imported — ..."), and no `<id>.backup-<unix_ts>.json` appears in `%APPDATA%\KeyGnosys\bindings`. |
| 14.5 | Drag a real `.keygnosys.json` file from Explorer onto the keyboard, first inside define mode, then outside it with click-through off. | The "Drop to import" highlight shows. The preview opens above the overlay and takes keyboard focus (Escape cancels it). Cancelling outside define mode leaves define mode closed. |
| 14.6 | With the user copy broken (hand-truncate `%APPDATA%\KeyGnosys\bindings\default.json`), drop an exported file on the keyboard. | The notice reads "Reset to shipped first.", nothing changes, and no `<id>.backup-<unix_ts>.json` appears. |

---

## Rows deliberately absent

**CapsLock debounce.** An earlier revision of row 2.8 required a sub-30 ms
CapsLock double-press to be swallowed. Neither the implementation nor the SPEC
contains any such debounce — §6.3 does not mention one, and 30 ms appears
nowhere in the repository. The row tested an invented requirement, and it is not
reliably performable by hand. It has been rewritten to assert what the code
actually specifies. Adding a debounce to satisfy the old row would have been
implementing a feature to make a test pass; if debouncing is wanted, it needs a
SPEC change first.
