# Widgets and data presentation

The built-in widgets already handle focus, cursor movement, disabled rows and
theme colours. Choose one of them before writing a widget; choose a custom
widget only when the interaction is genuinely new.

## Selection table

| the question on screen | widget | the message you handle |
|---|---|---|
| one choice from a short list, Enter = take it | `OptionList` | `OptionList.OptionSelected` |
| one choice, but Enter means something else | `ListView` / `ListItem` | `ListView.Selected` |
| a compact choice that folds away | `Select` | `Select.Changed` |
| several choices | `SelectionList` | `SelectionList.SelectedChanged` (and `OptionSelected` per option) |
| a form with a few exclusive options | `RadioSet` / `RadioButton` | `RadioSet.Changed` |
| one boolean | `Switch` (or `Checkbox`) | `Switch.Changed` / `Checkbox.Changed` |
| rows of comparable fields | `DataTable` | `DataTable.RowSelected` |
| hierarchy | `Tree` | `Tree.NodeSelected` |
| an append-only stream of lines | `RichLog` (Rich) / `Log` (text) | none — you write to it |
| a step counter that must not invent bytes | `ProgressBar(total=steps)` | none — you `advance(1)` |
| a long-text or long-error pane | `Static` in a `VerticalScroll` | none |
| one action, mouse optional | `Button` | `Button.Pressed` |
| a one-off answer that must be typed | `Input` | `Input.Submitted` |
| a separator | `Rule` | — |

`Toast` exists but is not exported from `textual.widgets` (8.2.8) and its own
page says not to use it directly. Use `self.notify(...)` instead.

## The two list widgets, precisely

```python
from textual.app import ComposeResult
from textual.screen import Screen
from textual.widgets import OptionList
from textual.widgets.option_list import Option


class TargetScreen(Screen[str | None]):
    def compose(self) -> ComposeResult:
        yield OptionList(
            Option("abort: nothing is written", id="abort"),
            Option("sda  1.0 GiB  (serial ...)", id="sda"),
            Option("sdb  0.5 GiB  (no identity)", id="sdb", disabled=True),
            id="targets",
        )

    def on_mount(self) -> None:
        options = self.query_one("#targets", OptionList)
        options.highlighted = 1      # the first real entry, not the abort row
        options.focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(None if event.option_id == "abort" else event.option_id)
```

- `Option(id=...)` is a **string** id; the message carries `option`,
  `option_id` and `option_index` (all verified in 8.2.8). `option_id` is the
  answer you return; `option_index` is only a position and `option_id` is not
  derived from it, so a filtered or sorted list cannot desynchronise them.
- `disabled=True` keeps a row visible **and visible as refused**. Hiding it
  is how a user ends up wondering where their disk went.
- `highlighted` before `focus()` is how the safe default becomes the default:
  index 1 is the first real disk here, index 0 the abort row. An installer
  must not be one accidental Enter from the biggest disk.
- `OptionList` shows a border and a bold cursor row by default; do not
  override them.

`ListView` posts `Highlighted` and `Selected`; `Enter` selects, arrows move.
`SelectionList` is the multi-select version and takes `(prompt, value)`
pairs.

## Data: rows that stay readable at 78 columns

`Entry` below stands for whatever the core returns; the screen sees only
these four fields.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    name: str
    cls: str
    size: int           # bytes
    installable: bool


def fill_images(table: DataTable, entries: tuple[Entry, ...]) -> None:
    table.cursor_type = "row"
    table.zebra_stripes = True
    table.add_columns("image", "class", "size")
    for entry in entries:
        table.add_rows([(entry.name, entry.cls, f"{entry.size / 2**20:.1f} MiB")])
```

- `DataTable` methods need a running app: `add_columns()` measures its headers
  with the app's console, so fill the table from `on_mount` or later, not
  before `run()`.
- **Identity first, location second.** For a disk: model/serial/WWN, then
  `/dev/sdX`. A bus number is not an identity and must be labelled as such.
- **One unit per column, fixed decimals.** `f"{size / 1024**3:.1f} GiB"`, not
  raw bytes and not a mix of MiB/GiB in one column.
- **Comparable rows only.** A `DataTable` with one row is a `Static` with
  extra steps. Three lines of `Static` beat a table for three values.
- **No truncation without a way to see the rest.** If a cell can be longer
  than its column, put the full value in a detail line below the table.
- `zebra_stripes` and the cursor together are what make a wide row trackable
  by eye; turn both on for anything wider than three columns.
- The message names differ by `cursor_type`: `row` gives
  `RowHighlighted`/`RowSelected`, `cell` gives `Cell*`, `column` gives
  `Column*`.

## Text: `Static` vs `Label` vs `RichLog`

| use | widget | note |
|---|---|---|
| multi-line blocks, headings, status | `Static(markup=False)` | `update()` replaces the whole content |
| a short inline label | `Label` | also accepts Rich renderables |
| a growing log | `RichLog(wrap=True, markup=False)` | `write()` per line; keeps history |
| plain text log with no styling | `Log` | `write_line()` / `write_lines()` |

Rules:

- `markup=False` for **any** string that came from outside the screen. A
  device model called `[EVO] SSD` is markup otherwise, and the user sees
  `SSD` with a swallowed bracket.
- Prefer `add_class("bad")` over writing a colour into a `Rich` `Text`; the
  theme then still applies.
- Give a `Static` an `id` even when nothing queries it today: tests assert
  on `#status` far more often than on its text.
- `wrap=True` on `RichLog`: a serial console is 80 columns and one long line
  becomes a horizontal scroll that the user cannot see.

## Progress and long work

```python
def on_mount(self) -> None:
    self.run_worker(self._execute, thread=True, exclusive=True, exit_on_error=False)
    self.set_interval(1.0, self._tick)       # elapsed seconds, visibly alive

def _execute(self) -> None:                  # runs in a thread
    try:
        execution = self._run()              # your blocking call
    except Exception as error:               # exit_on_error=False: render it
        self.app.call_from_thread(self._failed, error)
    else:
        self.app.call_from_thread(self._done, execution)
```

`_run`, `_tick`, `_done` and `_failed` are the screen's own methods; the
worker calls one in a thread and the other two back on the UI thread.

- `thread=True` for blocking work (subprocess, disk I/O). A coroutine that
  blocks would freeze the screen; a thread must marshal UI updates with
  `call_from_thread`.
- `exit_on_error=False` and a `try/except` that renders the failure. The
  default is "print the traceback and die", which leaves a raw terminal.
- `ProgressBar(total=len(steps))` counts **things you can count**. If the
  core has no byte counter, do not invent one — a progress bar that lies is
  worse than an elapsed-seconds line.
- `show_eta=False` when the rate is unknown; an ETA that counts up is noise.
- No cancel button for an irreversible step. Say in one line that
  cancellation is not offered and why, once, on the screen.

## Empty and refused states are content, not absence

```python
def choice_line(entries: tuple[Entry, ...]) -> str:
    selectable = [entry for entry in entries if entry.installable]
    if not selectable:
        return "   no image is installable -- nothing can be written from here"
    if len(selectable) == 1:
        return f"   one installable image, preselected: {selectable[0].name}"
    return f"   {len(selectable)} installable images: up/down, enter"
```

Three properties, each of which a blank pane fails: it says **what is
missing**, **why**, and **what the operator can do now** (including "nothing
— Enter leaves"). Refused rows stay in the list with their reasons, not
filtered out.

## Anti-patterns

| don't | why | do |
|---|---|---|
| `DataTable` for 3 scalar values | columns of labels nobody reads | `Static` lines |
| ids that are positions (`"0"`, `"1"`) and re-derived by index later | the day the list is filtered or sorted, the id and the tuple disagree | meaningful ids; if you must, build both from one list in one place and never reorder |
| filtering out invalid choices | user cannot see why nothing is offered | disabled/section + reasons |
| `Input` for a choice | needs typing over serial, no validation | bindings + list |
| a button-only flow | no mouse over serial | keys first, buttons optional |
| `notify()` for a failure the user must act on | toasts expire | a `Static` line that stays |
| `notify(..., severity="success")` | severity is only `information`/`warning`/`error` (8.2.8) | render success in the screen |
| mutating `app.selection` from a widget | two owners of one value | assign a new frozen value and return it |

## Sources

- <https://textual.textualize.io/widget_gallery/> (visual index of every widget)
- <https://textual.textualize.io/widgets/option_list/>, <https://textual.textualize.io/widgets/list_view/>, <https://textual.textualize.io/widgets/list_item/>
- <https://textual.textualize.io/widgets/data_table/>, <https://textual.textualize.io/widgets/tree/>
- <https://textual.textualize.io/widgets/select/>, <https://textual.textualize.io/widgets/selection_list/>, <https://textual.textualize.io/widgets/radioset/>, <https://textual.textualize.io/widgets/switch/>, <https://textual.textualize.io/widgets/checkbox/>
- <https://textual.textualize.io/widgets/static/>, <https://textual.textualize.io/widgets/label/>, <https://textual.textualize.io/widgets/rich_log/>, <https://textual.textualize.io/widgets/log/>
- <https://textual.textualize.io/widgets/progress_bar/>, <https://textual.textualize.io/widgets/loading_indicator/>, <https://textual.textualize.io/widgets/rule/>
- <https://textual.textualize.io/widgets/button/>, <https://textual.textualize.io/widgets/input/>, <https://textual.textualize.io/widgets/masked_input/>
- <https://textual.textualize.io/api/widget/>, <https://textual.textualize.io/guide/widgets/>
- <https://textual.textualize.io/how-to/render-and-compose/> (render vs compose)
