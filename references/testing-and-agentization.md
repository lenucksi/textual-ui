# Testing and agent control

Two audiences drive the same app: a test, and an agent. Both need the same
things — stable handles, no timing assumptions, and a way to see what is on
screen without a human.

## A minimal unittest harness

`unittest` + `App.run_test()`, no pytest, no snapshot plugin:

```python
import unittest

from textual.app import App, ComposeResult
from textual.screen import Screen
from textual.widgets import OptionList
from textual.widgets.option_list import Option


class TargetScreen(Screen[str | None]):
    """The screen under test; defined here so this block runs as pasted."""

    def compose(self) -> ComposeResult:
        yield OptionList(Option("sda", id="sda"), Option("sdb", id="sdb"), id="targets")


class OneScreenApp(App[None]):
    """Drive exactly the screen under test, not the whole flow."""

    def __init__(self, screen: Screen) -> None:
        super().__init__()
        self._screen = screen

    def on_mount(self) -> None:
        self.push_screen(self._screen)


class TargetScreenKeys(unittest.IsolatedAsyncioTestCase):
    async def test_arrows_move_the_highlight(self) -> None:
        screen = TargetScreen()
        async with OneScreenApp(screen).run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            self.assertEqual(screen.query_one("#targets", OptionList).highlighted, 0)
            await pilot.press("down")
            await pilot.pause()
            self.assertEqual(screen.query_one("#targets", OptionList).highlighted, 1)
```

`pytest-textual-snapshot` is deliberately not used here: it is a pytest plugin
(and pytest is not a dependency here), and an SVG diff proves a screen *looks*
the same, not that the flow is safe. Take screenshots as evidence, not as gates.

## `run_test` and `Pilot`

```python
async def drive(app: App[None]) -> None:
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        await pilot.press("down", "enter")
```

| call | what it does |
|---|---|
| `run_test(size=(w, h), headless=True, message_hook=None)` | async context manager returning a `Pilot`; default size **80x24** (also `tooltips=`, `notifications=`) |
| `pilot.press("down", "enter")` | one key event per string; same names as bindings |
| `pilot.click("#next")`, `pilot.hover(...)` | mouse, by selector — irrelevant over serial, useful for widgets that only work by mouse (a smell) |
| `pilot.pause(delay=None)` | wait until pending messages are processed (optionally after a delay) |
| `pilot.resize_terminal(w, h)` | real resize, fires `Resize` |
| `pilot.exit(result)` | leave the app with a result |
| `pilot.wait_for_animation()` | if an animation really must finish |

Verified method list in 8.2.8: `click`, `double_click`, `hover`, `mouse_down`,
`mouse_up`, `press`, `pause`, `resize_terminal`, `triple_click`, `exit`,
`wait_for_animation`, `wait_for_scheduled_animations`, `app`.

Rules:

- **`await pilot.pause()` after anything asynchronous.** A press that posts a
  message and a `query_one` in the next line race otherwise, and the test
  fails once a week.
- **Press keys, do not call `action_*`.** A test that calls the action proves
  the method works; it does not prove the key is bound, the footer says so,
  or the focused widget does not eat it.
- **Two sizes minimum**: `(80, 24)` and something hostile like `(40, 12)`.
  Layout bugs are size bugs.
- `message_hook` is the cheapest way to see the message flow when a test
  hangs (it receives every `Message`).

## What to assert

| goal | assertion |
|---|---|
| which screen is active | `type(app.screen).__name__ == "TargetScreen"` |
| focus is where the user looks | `app.focused is screen.query_one("#targets")` |
| text a `Static` shows | `str(widget.render())` (works for `Static` and `Label`) |
| a list's contents | `option_count`, `get_option_at_index(i).id`, `highlighted` |
| nothing was selected | `disabled` on the option / `options.highlighted is None` |
| a log grew | `len(log.lines)` |
| the exit path | `app.return_code` after the screen closes the app |
| a refusal happened | the screen's own result / the message string |

Do **not** assert:

- **regions of widgets inside a scroll container** — they legitimately extend
  past the screen, that is what scrolling is. Assert the viewport
  (`#body`) fits and that the content is reachable.
- **exact colours** — they come from the theme; a theme change is not a bug.
- **rendered pixels** — no font, no terminal, no guarantee.
- **`sleep`** — if a worker needs time, wait for the message it posts.

## Screenshots without a plugin

```python
svg = app.export_screenshot(simplify=True)      # SVG text, current screen
app.save_screenshot("target.svg", path="tmp")   # writes it
```

`export_screenshot(title=None, simplify=False)`: `simplify=True` merges
adjacent segments with the same style, which makes the file smaller and
diffable. `save_screenshot(filename=None, path=None, time_format=None)` writes
it; keep it under a scratch path, never commit screenshots.

For a *real* run (a serial console, a PTY) there is an
environment switch:

```sh
TEXTUAL_SCREENSHOT=2 TEXTUAL_SCREENSHOT_LOCATION=/path/to/tmp \
  python3 -m myapp.tui
```

Two seconds after start, Textual writes an SVG of the screen. The value is
read at **import time** (module-level constant), so it must be in the
environment of the process, not set inside the app.

A screenshot is evidence for a human or a vision model — it is not an
assertion. Use it to confirm that a screen is not blank, not to prove a flow.

## Agent control: the contract

An agent (or a test) needs to answer "where am I, what is offered, what
happens if I press this" without reading your source.

1. **Stable widget ids.** Every widget an agent touches has an `id` that is a
   noun (`#targets`, `#status`, `#progress`), never an index or a translated
   string.
2. **Stable screen class names.** The screen is identified by its class
   (`TargetScreen`), which is also what a traceback names. One class per step;
   renaming is a breaking change for tests.
3. **State is readable from the widget tree**, not from stdout: a
   `#status` `Static` holds the current sentence, a `ProgressBar` holds
   `progress`/`total`, a disabled option is `disabled`.
4. **Every key in the flow is in `BINDINGS`**, so `active_bindings` is the
   truth an agent can enumerate:

   ```python
def keys_of(screen) -> list[str]:
    return sorted(screen.active_bindings)
   ```

5. **No hidden confirmation.** If a key does something irreversible, the
   screen says so before the key is pressed (a `Static`, not a toast).
6. **A log line per state change** is optional but cheap: `self.log(...)`
   goes to `TEXTUAL_LOG` when set, which is the only channel that survives a
   crash into a raw terminal.

## Driving it over a PTY (the real console)

The logic tests run headless; the real app runs on a serial console. The two
are not interchangeable, and the difference is one byte: `\r`.

- **The pty must be raw.** In a cooked pty the line discipline turns `\r`
  into `\n`, the firmware/app never sees an Enter, and every menu that
  answers to Enter looks broken while arrows work. `stty raw -echo` (or the
  `raw: true` spawn option) is not optional.
- **Press Enter once after connecting.** A serial console is silent until it
  is woken; that wake keystroke is consumed by the guest.
- **Read the screen before the next key.** Never blind-Enter into a menu: the
  highlighted entry is drawn separately from the list, and Enter does what
  the highlight says.
- **Assert on anchor strings** that the screen really prints
  (`"== Choose the target"`, `"FAILED"`), not on escape sequences, and not on
  column positions.
- Give every wait a timeout and treat a timeout as a failure with the last
  200 lines of the buffer attached.

## Anti-patterns

| don't | why | do |
|---|---|---|
| assert on a widget inside a `VerticalScroll` having `region.bottom <= 24` | scrolled content is *supposed* to overflow | assert the viewport and reachability |
| `await asyncio.sleep(0.5)` then assert | flaky on a loaded machine | `await pilot.pause()` or wait for the message |
| call `screen.action_select()` directly | proves nothing about bindings | `await pilot.press("enter")` |
| one test at 80x24 only | hides every narrow-terminal bug | add `(40, 12)` |
| snapshot diff as the gate | proves pixels, not safety; needs a pytest plugin | assertions on state + screenshots as evidence |
| asserting an exact colour | theme-dependent | assert the class / the word |
| a test that types into an `Input` for a flow that should be keys | locks in the wrong design | keys + list |

## Sources

- <https://textual.textualize.io/guide/testing/> (`run_test`, `Pilot`, pause, sizes, snapshot plugin)
- <https://textual.textualize.io/api/pilot/> (`press`, `click`, `hover`, `pause`, `resize_terminal`, `exit`, `wait_for_animation`)
- <https://textual.textualize.io/api/app/> (`run_test`, `export_screenshot`, `save_screenshot`, `return_code`, `exit`)
- <https://textual.textualize.io/api/constants/> (`TEXTUAL_SCREENSHOT`, `TEXTUAL_SCREENSHOT_LOCATION`, `TEXTUAL_LOG`)
- <https://textual.textualize.io/guide/devtools/> (`textual run`, `textual console`, `textual keys`, `textual diagnose`)
- <https://textual.textualize.io/guide/queries/> (`query_one` with selector and type)
- <https://textual.textualize.io/guide/app/> (exit, return code, suspend)
- <https://textual.textualize.io/guide/workers/> (worker states, `exit_on_error`, `call_from_thread`)
- <https://textual.textualize.io/api/worker/>, <https://textual.textualize.io/api/work/>
