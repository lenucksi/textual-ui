# Layout and TCSS

Everything here is textual 8.2.8. CSS in Textual is not browser CSS: there
are no media queries, no flexbox, no floats, and the type selector matches
base classes.

## Units (`<scalar>`)

| unit | example | meaning |
|---|---|---|
| cell | `10` | fixed cells (rows or columns) |
| fraction | `1fr` | share of the leftover space |
| percent | `50%` | share of the **container** |
| width/height percent | `25w` / `75h` | percent of the container's width/height |
| viewport | `25vw` / `75vh` | percent of the terminal |
| `auto` | `height: auto` | optimal size for the content, no scrolling |

`height: 1fr` on exactly one region per container; `auto` everywhere you
want text to stay whole. Two `1fr` siblings split the leftover space, which
is how a two-pane layout is built without arithmetic.

## Containers you actually need

`Vertical`, `Horizontal`, `Grid`, `VerticalScroll`, `HorizontalScroll`,
`ScrollableContainer`, `Container`, `Center`, `Middle`, `CenterMiddle`,
`ItemGrid`, plus `HorizontalGroup`/`VerticalGroup` (spacing only).

```python
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Footer, Static

def compose(self) -> ComposeResult:
    with VerticalScroll(id="body"):
        yield Static("== Overview", id="header", markup=False)
        with Horizontal(id="facts"):
            yield Static("", id="medium", markup=False)
            yield Static("", id="network", markup=False)
    yield Footer()
```

```css
#facts > Static { width: 1fr; }   /* measured: without this both take 100% */
#facts          { height: auto; }
```

`with X():` is the readable form when the container has children and no
return value. Pass `id=`/`classes=` on the container itself; a container
with no id cannot be styled per screen and cannot be asserted on.

**A `Horizontal` does not divide its children for you.** A plain
`Static`/`Label` child takes the full container width, so the second pane
starts at column 80 and is off-screen (measured); `width: 1fr` per child is
what makes the split.

## Grid

```css
#facts {
    layout: grid;
    grid-size: 2 3;          /* 2 columns, 3 rows (rows may be omitted) */
    grid-columns: 1fr 2fr;
    grid-rows: auto 1fr auto;
    grid-gutter: 0 1;        /* vertical horizontal gap */
}
```

- `grid-size: 3;` = three columns, rows added as needed.
- `grid-columns`/`grid-rows` are **track sizes**, `grid-size` is the count.
  Mixing them up is the most common grid bug.
- Children fill cells left-to-right, top-to-bottom; a child can span with
  `column-span`/`row-span`.
- Omit rows entirely for a form that grows with its content.

## Dock, layers, offset

```css
#status { dock: bottom; height: 1; }
#banner { dock: top; height: auto; }
```

`dock` takes a widget out of the flow and pins it to an edge; the remaining
area is what `1fr` fills. Use it for one bar, not for a layout.

Layers are for things that must overlap (a banner over content, a modal):

```css
#dialog {
    layers: base overlay;
}
#dialog > .hint { layer: overlay; }
```

Layers are painted in **declaration order**: later names sit on top of earlier
ones, and `layer` on a child only works if an ancestor declared that name.
Only reach for layers when z-order is the actual problem. A `ModalScreen` is
usually the better answer.

## The 80x24 recipe

At 80 columns with one column of padding each side you have 78 usable cells.
At 24 rows: `Header` (1) + a heading (1) + `Footer` (1) leave 21 for the body;
without a `Header`, 22.

```css
Screen        { background: $surface; color: $text; }
#body         { height: 1fr; padding: 0 1; }
#header       { text-style: bold; }
#targets      { max-height: 12; }
#status       { height: auto; color: $text-muted; }
ConfirmModal  { align: center middle; background: $background 60%; }
#dialog       { width: 78; height: auto; max-height: 90%; padding: 1 2;
                border: thick $error; background: $surface; }
```

Measured behaviour worth knowing (8.2.8 defaults):

- `OptionList` and `DataTable` are `height: auto` and **size to content in
  height**; their width is already the pane's (an `OptionList` fills the
  container: 80 cells at 80 columns, 76 of them content inside border and
  padding), so no `width:` rule is needed. `max-height` is the rule that
  matters.
- An `OptionList` squeezed by a sibling in a `Horizontal` gets zero columns
  and 8.2.8 raises `ValueError: range() arg 3 must not be zero`. Give the
  panes widths (see above).
- `OptionList` already has `border: tall $border-blurred` and
  `:focus { border: tall $border; }`, and its highlighted row is
  `text-style: bold` when focused. **Do not restyle a built-in's focus
  state** — you will remove the weight cue that makes it legible.
- `Footer` is 1 row; `Header` is 1 row; `LoadingIndicator` wants space and
  is a poor fit for a 1-row status line (use a `Static` word instead).

## Resize: there are no media queries

TCSS has no size-conditional rules. Adapt in code, once, in the screen:

```python
from textual import events

def on_resize(self, event: events.Resize) -> None:
    narrow = event.size.width < 60
    self.query_one("#facts").set_class(narrow, "stacked")
```

```css
#facts.stacked { layout: vertical; }
```

Design so that resizing is optional: `fr`/`auto`/`max-height` plus one scroll
container already survive 40x12 and 200x60 without a single branch. Reach for
`on_resize` only when a two-column layout genuinely must become one.

`events.Resize` carries `size` (a `Size` with `.width`/`.height` in cells)
and bubbles.

## Theming

```python
from textual.theme import Theme

def on_mount(self) -> None:
    self.register_theme(
        Theme(name="lab", primary="#88c0d0", error="#bf616a", dark=True)
    )
    self.theme = "lab"
```

Only `name` and `primary` are required. Base colours: `primary`, `secondary`,
`accent`, `foreground`, `background`, `surface`, `panel`, `boost`, `warning`,
`error`, `success`. Textual derives `$primary-darken-1`, `$error-lighten-2`,
`$text-error`, muted variants and more.

Variables a screen should use, and nothing else:

| variable | use |
|---|---|
| `$text` | body text on any background |
| `$text-muted` | secondary/supplementary lines |
| `$text-disabled` | genuinely disabled text |
| `$text-error` / `$text-warning` / `$text-success` | status words |
| `$primary` | emphasis, focused border |
| `$surface`, `$panel` | dialog and bar backgrounds |
| `$border`, `$border-blurred` | focused / unfocused borders |
| `$accent` | one thing that must draw the eye |

Built-in themes in 8.2.8 include `textual-dark` (default), `textual-light`,
`ansi-dark`, `ansi-light`, `nord`, `gruvbox`, `dracula`, `monokai`,
`solarized-*`, `catppuccin-*`, `tokyo-night`, `flexoki`, `atom-one-*`,
`rose-pine*`. `textual-dark`/`textual-light` blend colours and are readable
by construction; the ANSI variants exist for terminals where that blending
is the problem.

## Selectors worth knowing

```css
Static            { }            /* type selector, also matches subclasses */
#targets          { }            /* id (unique per container, immutable) */
.bad              { }            /* class (mutable: add/remove/toggle) */
#body > Static    { }            /* direct child */
OptionList:focus  { }            /* pseudo-class */
#panel:focus-within { }          /* a child has focus */

#panel {                         /* nesting: `&` is the parent selector */
    border: solid $border-blurred;
    &:focus { border: double $border; }
}
```

Pseudo-classes that exist in 8.2.8: `:focus`, `:blur`, `:focus-within`,
`:hover`, `:disabled`, `:enabled`, `:can-focus`, `:empty`, `:dark`, `:light`,
`:ansi`, `:nocolor`, `:inline`, `:first-child`, `:last-child`,
`:first-of-type`, `:last-of-type`, `:even`, `:odd`.

There is **no** `:checked`, no size query, and no pseudo-class for app state:
that last one is a class you set from Python.

`:nocolor` matches when `NO_COLOR` is set in the environment; `:ansi` when
the app runs with ANSI colours. Both are worth one rule each — see
`keyboard-focus-a11y.md`.

## Anti-patterns

| don't | why | do |
|---|---|---|
| `Horizontal` without `width: 1fr` on children | every child takes 100%, all but the first are off-screen | set widths per pane |
| `width: 100` on a dialog | 100 > 78 on the real console | `width: 78` or `max-width: 100%` |
| `height: 100%` inside a scroll container | percentage of a scrolled area is not the screen | `1fr` on the region, `auto` on content |
| two `VerticalScroll` siblings | two focus traps, invisible scrollbars over serial | one scroll container per screen |
| hex colours in a screen | breaks every other theme, unreadable on light | theme variables |
| restyling `OptionList:focus` | deletes the built-in non-colour cue | style `#id` around it |
| `opacity: 0` to hide | element still takes space and focus | `display: none` (removes from layout) |
| `visibility: hidden` for a spacer | keeps the box, hides the text — looks broken | `display: none` or a real spacer |

## Sources

- <https://textual.textualize.io/guide/CSS/> (stylesheet, selectors, combinators, variables, nesting)
- <https://textual.textualize.io/guide/layout/> (vertical, horizontal, grid, docking, layers, offsets)
- <https://textual.textualize.io/guide/styles/> (styles object, colours, box model, dimensions)
- <https://textual.textualize.io/css_types/scalar/> (units table)
- <https://textual.textualize.io/css_types/border/> (border type names)
- <https://textual.textualize.io/styles/width/>, <https://textual.textualize.io/styles/grid/grid_size/>, <https://textual.textualize.io/styles/outline/>
- <https://textual.textualize.io/how-to/center-things/> (`align` on the container, not the child)
- <https://textual.textualize.io/how-to/design-a-layout/> (sketch, work outside in, placeholders)
- <https://textual.textualize.io/how-to/work-with-containers/>
- <https://textual.textualize.io/guide/design/> (themes, base colours, text colour, muted colours)
- <https://textual.textualize.io/events/resize/>
