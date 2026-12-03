---
name: textual-ui
description: Use this skill before writing, changing, reviewing or debugging any Textual (Python TUI) screen - including when the user only says "add a screen", "the menu looks wrong", "it must work over the serial console", or hands over a .tcss file. Covers Screen/ModalScreen structure, widget choice (OptionList, DataTable, Tree, Select, RichLog), TCSS layout and theming, 80x24 and 115200-baud serial constraints, focus order and keybindings, the keys/help panel, loading/empty/error/blocked/success states, accessibility without colour-only meaning, stable IDs so an agent can drive the UI, testing with Pilot/run_test plus headless screenshots, and the textual-serve web bridge. Not for web CSS/Tailwind/React, curses, prompt_toolkit, or non-UI Python.
---

# Textual UI

Textual is a Python TUI framework. This skill is for building a screen that a
human operates on a **keyboard in a small terminal** and that an agent can
also drive and assert on. It is written against **textual 8.2.8**, and every
API shown here was checked against the
installed package (see *What is verified* at the end).

## First rule: the UI renders, something else decides

A Textual screen is a view. It reads values that already exist, shows them,
collects one answer, and returns it. It does not parse arguments, build a
plan, write a report, or invent a second answer to a question the core
already answers.

Reading a fact is not deciding: the screen that presents the image store is
allowed to measure it once, and puts the result into the shared value so that
no other screen measures it again. What a screen must never do is *decide*
with that fact — filter a device list by its own rule, pick a "best" image,
or soften a refusal.

This is not tidiness. A screen that recomputes a decision is a second answer
to the same question, and the second answer is the one that runs on the
machine where it matters. Concretely, for an installer UI:

| the screen may | the screen may not |
|---|---|
| render a value handed to it | re-measure what the core already measured, to second-guess it |
| call a core reader that returns facts (`list_devices`, `store`) | filter, rank or re-implement the rule (`candidates`, `pin_target`, `confirm`) |
| call one core function that answers a question (`confirm`, `reselect`) | build a `Plan`, `argv`, or a report |
| own its pixels, keys and focus | own the order of screens or the words of a warning |
| say "the core refused, here is its sentence" | paraphrase a warning about what happens to a disk |

If a screen needs a fact, the fact comes in through a constructor argument or
a returned dataclass. If it needs a decision, the decision comes back from
the core as a value the screen renders.

## Before composing: five questions

Answer these first; each one removes code you would otherwise write.

1. **What is the one thing this screen asks or shows?** A screen that shows
   and asks is two screens.
2. **Which value does it hand back, and who moves next?** Return an answer
   (intent + state); do not push the successor.
3. **What are the four other states?** loading, empty, blocked, error. The
   happy path is one of five.
4. **What is on screen at 80x24 with 78 usable columns?** Count the rows.
5. **Which keys, and what does the footer say?** If a key is not in the
   footer or the help panel, it does not exist.

## Choosing the surface

| need | use | why |
|---|---|---|
| a step in a flow, full screen | `Screen[T]` subclass | has its own `BINDINGS`, `CSS`, and a result |
| one question over the current screen | `ModalScreen[T]` + `dismiss(answer)` | disables the screen under it without unmounting it |
| a reusable piece inside a screen | compound `Widget` with `compose()` | one class, testable by `query_one` |
| a small leaf that draws itself | `Widget` with `render()` | no children to manage |
| nothing custom at all | `Static`, `Label`, `OptionList`, `DataTable` | the built-ins are already keyboard- and theme-aware |

Prefer the built-in widget over a custom one: they carry focus styling,
cursor movement, disabled states and theme variables that a hand-rolled
widget gets wrong at 3 a.m. `OptionList` for "pick one and Enter",
`ListView` for "pick one, Enter may mean something else", `DataTable` for
columns of comparable rows, `Tree` for hierarchy, `RichLog` for an append-only
stream. See `references/widgets-and-data.md`.

## Layout: the 80x24 shape that works

```python
def compose(self) -> ComposeResult:
    with VerticalScroll():          # the body: everything that may overflow
        yield Static("== Choose the target", id="header", markup=False)
        yield Static("", id="status", markup=False)
        yield OptionList(id="targets")
        yield Static("", id="reasons", markup=False)
    yield Footer()                  # 1 row, always
```

- `VerticalScroll` around the body, `Footer` after it. `Header` and `Footer`
  are 1 row each (`Header.tall` makes it 3); a `Static` heading costs 1 row
  and no widget.
- A `Horizontal` does not divide its children: without `width: 1fr` per
  child, the second pane starts off-screen (measured).
- Never a fixed width wider than 78 cells; dialogs use `width: 78` or
  `width: auto` with `max-width: 100%`.
- `height: 1fr` on the region that should absorb the leftover rows,
  `height: auto` on text you want to keep whole, `max-height` on a list you
  do not want to eat the screen.
- Lists and tables are **content-sized by default** (`OptionList`,
  `DataTable` both declare `height: auto`). Set `width: 100%` and a
  `max-height` explicitly, or they will look like a floating box.
- One scroll container per screen. Nested scrolling is a trap on a serial
  console: the user cannot see which region has the focus.
- Full syntax, units and theming: `references/layout-and-tcss.md`.

## TCSS: theme variables only

```css
#status      { color: $text-muted; }
#status.bad  { color: $text-error; text-style: bold; }
#dialog      { border: thick $error; background: $surface; }
```

Rules that keep a screen legible on every terminal:

- **No hex literals in screen CSS.** Use `$text`, `$text-muted`,
  `$text-error`, `$text-warning`, `$text-success`, `$primary`, `$surface`,
  `$panel`, `$border`, `$border-blurred`, `$accent`. The theme guarantees
  contrast; your `#808080` does not.
- **State is a class, not a colour assignment**: `add_class("bad")`,
  `remove_class("bad")`. `set_class(name, bool)` when it is one line.
- **No animation on the serial profile.** `TEXTUAL_ANIMATIONS=none` in the
  environment before `import textual`, or `app.animation_level = "none"`
  after construction (both verified in 8.2.8).
- **`markup=False` on every `Static` that shows text you did not write** —
  device names, error strings, paths. Square brackets in a model string
  become markup otherwise.
- **No `grid-size` guessing**: `grid-size` sets columns (and optionally
  rows); `grid-columns`/`grid-rows` set tracks. They are different rules.

## States, not just the happy path

Every screen ships five renders, and each one is a `Static` with an `id`
that a test can assert on:

| state | what it looks like | rule |
|---|---|---|
| loading | `"   reading ..."` in `$text-muted` | only when work is really running; stop it when it ends |
| empty | a sentence, not a blank pane | say why it is empty and what would fill it |
| blocked | the core's refusal, verbatim, in `$text-error` | no "continue anyway" that the core did not offer |
| error | `type(exc).__name__: exc` in `$text-error` + the next step | never a traceback into the alternate screen |
| success | what happens next, in the same words the core used | a success that does not say what changed is a guess |

A failed worker with `exit_on_error=False` must set the error state itself;
otherwise the screen sits at "reading ..." forever. Never leave a spinner as
the only evidence that something is happening.

## Keyboard, focus, help

- **Keyboard only.** No screen may require typed text. The one exception is
  a confirmation token that exists *because* a destructive action must not
  happen on one keypress — keep it ≤ 3 characters over serial.
- Bindings live on the class that owns the action. `Binding(key, action,
  description, show=...)`; `show=False` for keys the footer should not
  advertise (arrows, tab, ctrl+c alias).
- One key, one meaning, app-wide. `Escape` is back, `q` is quit, `?` is the
  keys panel. `priority=True` only for the single always-available exit.
- `Tab`/`Shift+Tab` must reach every focusable thing in reading order. Use
  `AUTO_FOCUS` or an explicit `focus()` in `on_mount`, never both.
- The help panel is a **widget mounted into the current screen**
  (`action_show_help_panel`, `HelpPanel`, 33% width, min 30 columns) — not a
  screen. Bind it to `question_mark`; a `?` that opens a screen is a second
  navigation model.
- Details, key-name reality and dead keys: `references/keyboard-focus-a11y.md`.

## The serial profile (115200 baud)

Such a screen is operated over a 115200-baud serial console: ~11.5 kB/s of
text, no mouse, and a terminal whose font is older than the app.

- **Animations off.** `TEXTUAL_ANIMATIONS=none` (see above). A fade is a
  repaint, and a full 80x24 repaint is tens of kilobytes — seconds on the
  wire, not milliseconds.
- **Few full-screen paints.** Each screen switch repaints 80x24; keep screens
  to one task so the operator does not page through decoration.
- **No mouse-only affordance.** Hover, click and drag do not exist. Anything
  that needs them needs a key.
- **Typed input is a cost, not a feature.** Every typed character is an echo
  round trip over the line. The only typed field allowed is the confirmation
  token, and it is ≤ 3 characters.
- **Text before glyphs.** Headings written as `== Choose the target` survive
  every font; a layout built from box-drawing characters depends on one.
- **Two sizes, always.** 80x24 is the floor; test 40x12 as well. A layout that
  only works at 80 columns is a layout that fails on a narrower console.

## Accessibility a terminal can actually deliver

Textual has **no screen-reader support**; it is on the project roadmap, not in
the framework (verified: roadmap lists "Accessibility" and "Integration with
screen readers" as planned). So accessibility here means: legible, operable
without a mouse, and not dependent on colour.

- Contrast comes from theme variables, never hand-picked colours.
- **Never colour-only.** Pair every colour with a word (`"FAILED"`), a shape
  (`border: double` while focused vs `solid` when not) or a weight
  (`text-style: bold`). Status text is the cheapest and most reliable cue.
- **Focus must be visible without colour**: change the border *glyph* on
  `:focus`, not only its colour.
- **Reduced motion**: `TEXTUAL_ANIMATIONS=none` is the whole feature; there
  is no `prefers-reduced-motion` in TCSS.
- **Monochrome is testable**: `NO_COLOR=1` runs the app without colour and
  `:nocolor` matches. Run the screen once that way; the words must still
  carry the state.
- Do not use `opacity` alone to mean disabled — `:disabled` already dims, and
  a dimmed element with no explanation reads as a rendering bug.

## Agent controllability

An agent drives the same app through `App.run_test()` and `Pilot`, or over a
PTY. Both need handles that do not move:

- **Every widget an agent or test touches has an `id`**; ids are stable
  strings, not indices (`#targets`, not `#list-2`).
- **Screen identity is the class name** (`type(app.screen).__name__`); keep
  one class per step and do not rename it casually. `SCREENS`/`MODES` keys
  are only for screens pushed by name.
- **No timing assumptions.** `await pilot.pause()` after every press that
  changes state; a worker finishes when a message says so, not after
  `sleep`.
- **A screenshot is a text artefact**: `app.export_screenshot(simplify=True)`
  returns SVG; `App.save_screenshot()` writes it. `TEXTUAL_SCREENSHOT=<s>`
  makes a real run save one after *s* seconds (read at import time).
- Testing recipes, PTY rules and what *not* to assert:
  `references/testing-and-agentization.md`.

## The web bridge

`textual serve app.py:App` (from `textual-dev`, driving `textual-serve`)
serves the *same* App class in a browser. It is off by default, loopback
only, and it is not a web frontend: one App **subprocess per websocket
connection**, no authentication, `TEXTUAL_FPS=60` forced in the child.

That has one consequence that must be designed for, not discovered: two
browser tabs are two installers. A single-writer lock is a requirement of
the bridge. Full constraints: `references/web-bridge.md`.

## Reference map

| read this | when |
|---|---|
| `references/layout-and-tcss.md` | sizing, grid, dock, layers, scroll, theming, 80x24 and resize |
| `references/widgets-and-data.md` | choosing a widget, formatting rows, empty/error text, what not to use |
| `references/keyboard-focus-a11y.md` | bindings, focus order, help panel, contrast, colour-blind and no-mouse rules |
| `references/testing-and-agentization.md` | `run_test`/`Pilot`, headless assertions, screenshots, PTY, stable handles |
| `references/web-bridge.md` | textual-serve, loopback, per-connection process, what to print and what never to expose |

## Checklist before you call a screen done

Run it, do not read it.

- [ ] `python -m unittest tests.tui_<screen>_test` (or the equivalent
      scratch test) is green, and the test drives keys, not internals.
- [ ] Headless at `size=(80, 24)` **and** at `size=(40, 12)`: no traceback,
      body scrolls, `Footer` still on screen, nothing clipped without a way
      to reach it.
- [ ] `TEXTUAL_ANIMATIONS=none` path exercised (serial profile) — no
      animation, no spinner-only state.
- [ ] `NO_COLOR=1` run: every state is still readable without colour.
- [ ] Five states rendered and each one assertable by `#id`: loading, empty,
      blocked, error, success.
- [ ] `grep -n "#[0-9a-fA-F]\{3,6\}" <screen>.py <screen>.tcss` finds no
      colour literal; all colours are `$variables`.
- [ ] Every `Static` showing foreign text has `markup=False`.
- [ ] `:focus` changes a **glyph** (border type), not only a colour.
- [ ] No line of content is wider than 78 cells; no `width:` above 78.
- [ ] Every key in the screen's `BINDINGS` appears in footer or help panel;
      no key has two meanings.
- [ ] The screen never calls the core to *decide*: no plan build, no argv, no
      report write, no second measurement.
- [ ] Refusals are the core's words, verbatim, and there is no "continue
      anyway" the core did not offer.
- [ ] `q`/`Escape` are refused with a reason whenever a writer is running.

## What is verified, and what is not

- **Verified against the installed package**: textual 8.2.8 in a project venv.
  Signatures, defaults and widget/css facts were read
  from the package; the behaviour was exercised headless (CSS parsed, keys
  pressed, help panel mounted, 80x24 and resize checked, modal dismissed,
  SVG exported).
- **Docs used**: `textual.textualize.io` (sitemap lastmod 2026-05-13), which
  is *older* than 8.2.8. Where a page describes an API the installed package
  does not have (`App.animation_level` as a class attribute), the installed
  package wins.
- **Not verified / do not claim**: screen-reader output, mouse behaviour on a
  real serial link, font coverage of box-drawing characters on a VGA console,
  and the baud-rate cost of a full repaint (arithmetic from 115200 bit/s, no
  measurement on real hardware).
