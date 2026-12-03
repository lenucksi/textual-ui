# textual-ui

An agent skill for Textual (Python TUI) screens that a person operates at
**80x24 on a keyboard, with no mouse** — and that a test or an agent can drive
and assert on without a person.

Textual's documentation says what the API is. This skill says what to decide
at 80x24 with no mouse, and how a test asserts it.

MIT. The snippets are written for Python 3.10+ (`X | Y` unions) and were run
as pasted on CPython 3.14.10 against **textual 8.2.8** (see *Verified*).

## Install

```sh
git clone https://github.com/lenucksi/textual-ui.git
cp -r textual-ui ~/.config/opencode/skills/textual-ui   # OpenCode, every project
cp -r textual-ui ~/.claude/skills/textual-ui            # Claude Code, personal
```

Per project instead: `<project>/.opencode/skills/textual-ui/` or
`<project>/.claude/skills/textual-ui/`. Restart the client, or reload skills;
discovery works by scanning those directories, not by configuration.

The skill is a directory with a `SKILL.md` whose frontmatter `name` matches
the directory name, so copy the directory whole — the `references/` paths
inside `SKILL.md` are relative to it.

**If you are an agent operator:** point your agent at `SKILL.md`. It stands
alone; the references are optional depth.

## What is in it

`SKILL.md` is the entry point and carries the reference map. The five files it
routes to are `layout-and-tcss`, `widgets-and-data`,
`keyboard-focus-a11y`, `testing-and-agentization` and `web-bridge`.

## Verified

`verify/check_skill.py` ships with the skill, uses the standard library plus
installed textual, and prints PASS/FAIL per assertion. Last run **2026-12-03**
on CPython 3.14.10 with textual 8.2.8 — an excerpt of 44 assertions:

```
$ python3 verify/check_skill.py
PASS textual is the pinned 8.2.8 — installed: 8.2.8; the skill's claims are only checked against the pin
…
PASS python in references/widgets-and-data.md — 4 blocks compile
PASS CSS in references/layout-and-tcss.md — 7 blocks applied by textual
PASS list screen at 80x24: the list is full width, not a floating box — 78 of 80 cells
PASS list screen at 80x24: focus starts on the list — OptionList
PASS list screen at 80x24: the Footer is still on screen — rows 23..24 of 24
PASS list screen at 80x24: max-height caps the list — 12 rows for 20 options
PASS list screen at 80x24: arrows move the highlight — highlighted=2
PASS list screen at 40x12: the list is full width, not a floating box — 36 of 40 cells
PASS list screen at 40x12: the Footer is still on screen — rows 11..12 of 12
PASS help panel: ? mounts one HelpPanel into the current screen — 1 panel(s), screen still Screen
PASS help panel: 33% width, but never narrower than 30 columns — 30 columns at 80 wide
PASS help panel: a second ? takes it away again
PASS OptionList in a Horizontal: no width rules raises the error the skill quotes — ValueError: range() arg 3 must not be zero
PASS OptionList in a Horizontal: width: 1fr per child splits 80 into 40/40 — 40/40

44 passed, 0 failed, 0 skipped (textual 8.2.8)
```

The `…` stands for omitted output lines, not edited text: the full run also
covers the pinned version, `Binding`, `SelectionList`, `Server`, the `serve`
CLI, `run_test`, `Pilot` and the screenshot API.

What the script checks: the pinned version; the signatures the skill quotes
verbatim (`Binding`, `Server`, `SelectionList`'s messages, `OptionList`'s
message fields, `run_test`'s default size, the `Pilot` methods, the screenshot
API); every CSS block, applied by a real `App` so properties and values are
validated; that every Python block compiles; and three probes — a list screen
at 80x24 and at 40x12, the help panel, and the `OptionList`-in-a-`Horizontal`
collapse the skill warns about.

What it cannot check: prose, behaviour on a real terminal or a serial line,
and how the CSS looks once your content is in it.

## Not verified — do not claim

- **Screen-reader output.** Textual 8.2.8 has no screen-reader support; the
  skill's accessibility advice means legible, operable without a mouse, and
  never colour-only.
- **The real baud cost of a repaint.** The ~11.5 kB/s figure is arithmetic
  from 115200 bit/s, not a measurement on a live link.
- **Font coverage of box-drawing characters on a VGA console.** The skill
  therefore writes headings as text (`== Choose the target`) instead of
  building layouts from glyphs.
- **The web bridge's packages.** `textual-serve` and `textual-dev` are
  optional; without them the script reports those assertions as SKIP (this run
  had 0, both were installed), and the bridge instructions are read from their
  source, not exercised here.

Screenshots are evidence, not gates, and are never committed — `.gitignore`
drops `*.svg`, and the screenshot assertion runs in memory
(`App.export_screenshot()` returns the SVG text).

## The same screen, twice

Naive — what most screens start as, with 30 options at 80x24:

```python
def compose(self) -> ComposeResult:
    yield Header()
    yield Static("Choose the target")
    yield OptionList(*options)
    yield Footer()
```

Measured: the list takes 22 of the 24 rows, the screen has one row of overflow
and scrolls, and the footer loses two columns to the screen scrollbar (78 of
80).

The same screen constrained to 80x24:

```python
def compose(self) -> ComposeResult:
    with VerticalScroll(id="body"):
        yield Static("== Choose the target", id="header", markup=False)
        yield OptionList(*options, id="targets")
    yield Footer()

def on_mount(self) -> None:
    # AUTO_FOCUS lands on the VerticalScroll; without this the arrows scroll.
    self.query_one("#targets", OptionList).focus()
```

```css
#body    { height: 1fr; padding: 0 1; }
#targets { max-height: 12; }
```

Measured: list capped at 12 rows, footer full width, no screen overflow, and
the arrows move the highlight.

## Status

- **Licence:** MIT (see `LICENSE`).
- **Python:** 3.10+ for the snippets as pasted (`X | Y` unions); textual
  8.2.8 itself requires 3.9+.
- **Version:** written against textual 8.2.8, which is the current release.
  That is a pin, not a promise: 8.3 is untested. When it lands, run
  `verify/check_skill.py` — it fails on any quoted signature that moved.
- **Feedback:** open an issue at
  <https://github.com/lenucksi/textual-ui/issues>.

## Not affiliated with Textualize

This is an independent write-up of how to use Textual; it is not affiliated
with, endorsed by, or published by Textualize.io, the authors of Textual.
