# Keyboard, focus, accessibility

A terminal UI is operated with keys the *terminal* chose to pass on. That one
sentence explains most of the bugs in this file.

## Bindings

```python
from typing import ClassVar

from textual.binding import Binding, BindingType
from textual.screen import Screen


class TargetScreen(Screen[str | None]):     # the screen's result type
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("enter", "select", "Select", show=False),
        Binding("question_mark", "app.toggle_help_panel", "Keys"),  # see below
        Binding("q", "app.quit", "Quit"),
        Binding("escape", "app.back", "Back"),
    ]
```

`Binding(key, action, description="", show=True, key_display=None,
priority=False, tooltip="", id=None, system=False, group=None)` — verified in
8.2.8. `system=True` marks the binding as a system one and removes it from
the keys panel.

- `show=False` hides the key from `Footer` but keeps it working. Use it for
  arrows, tab, and aliases; a footer of nine keys is a footer nobody reads.
- `key_display="⏎"` changes only the label, not the binding. Handy when the
  key name is unreadable (`question_mark`).
- `description` is the word in the footer and in the help panel. Write it as
  a verb: `Select`, `Back`, `Quit`, `Keys`.
- `priority=True` means "checked before the focused widget's bindings and not
  overridable". Exactly one binding deserves it: the way out.
- Action targets: `action_name` (this node), `app.action_name`,
  `screen.action_name`. A screen binding `enter` only fires when nothing
  focused consumes it — and `OptionList`, `Input`, `Button` all consume it.

`check_action` is the correct way to make a binding conditional:

```python
class TaskScreen(Screen[None]):
    executing = False        # True while a writer is running

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action in ("quit", "back") and self.executing:
            return None      # disabled, still visible, greyed in the footer
        return True
```

`True` = enabled and visible, `False` = disabled and hidden, `None` =
disabled but visible. Greyed-out is the honest rendering of "you cannot do
this now"; a key that silently does nothing is not. Keep the `action_` method
refusing as well — the footer is a hint, not a gate.

## Which keys exist

Textual receives what the terminal forwards. Universally safe: letters,
digits, `space`, `enter`, `escape`, `tab`, `shift+tab`, arrows, `home`, `end`,
`pageup`, `pagedown`, `f1`–`f10`, `ctrl+<letter>`, `shift+<letter>`.

Risky or lost: `cmd`/`option` (macOS), the Windows key, `ctrl+shift+<letter>`
on some terminals, anything a multiplexer eats. `ctrl+s`/`ctrl+q` are flow
control and `ctrl+z` suspends *outside* a running app; inside one the terminal
is in raw mode, but the emulator or a multiplexer can still intercept them.

Names used in code: printable characters as themselves (`"q"`, `"?"` is
`"question_mark"`), modifiers with `+` (`"ctrl+c"`, `"shift+tab"`), and
comma-separated sequences for multi-key bindings (`"g,g"`). The CLI
`textual keys` prints the name of whatever you press — use it instead of
guessing.

## Defaults you inherit (and may be silently overriding)

| key | default action | consequence |
|---|---|---|
| `ctrl+q` | `quit`, **priority** | always available; a screen cannot take it away |
| `ctrl+p` | command palette (`ENABLE_COMMAND_PALETTE = True`) | a **text filter** in a keyboard-only UI; set `False` |
| `ctrl+c` | `screen.copy_text` | rebinding it to quit removes copy |
| `tab` / `shift+tab` | `focus_next` / `focus_previous` | must reach everything |

`ENABLE_COMMAND_PALETTE = False` on an app that must be driven by single
keys: the palette asks the user to type, and over serial every character is
echoed at 115200 baud.

## Focus

- A widget is focusable only with `can_focus=True`, set on the class:
  `class Rows(Widget, can_focus=True): ...`. Nothing focusable means `Tab`
  does nothing and the footer shows only app bindings.
- `AUTO_FOCUS` is a selector. `App.AUTO_FOCUS = "*"` (the default) focuses
  the first focusable widget after a screen composes. `Screen.AUTO_FOCUS`
  defaults to `None`, which means *inherit the app's value* — not "disable".
  Set it to a selector to redirect focus for one screen, or to `""` to switch
  auto-focus off there.
- Explicit and predictable beats clever:

```python
def on_mount(self) -> None:
    options = self.query_one("#targets", OptionList)
    options.highlighted = 0      # safe default first
    options.focus()
```

- Focus order is DOM order = `compose()` order. If the reading order is right,
  the tab order is right for free. `focus_next(selector)` and
  `focus_previous(selector)` restrict the cycle to a region when a screen has
  two independent areas.
- `set_focus(widget, scroll_visible=True)` when focus must move *and* bring
  the widget into view — the default on a long scrollable form.
- After a screen is pushed, focus goes to its `AUTO_FOCUS` target, not to
  whatever had focus before. Assert this in a test; a screen that opens with
  no focus looks frozen.

## The keys panel

`action_show_help_panel` **mounts a `HelpPanel` widget into the current
screen** (33% width, min 30 columns, right side). It is not a screen and it
does not change `app.screen`. `action_hide_help_panel` unmounts it.
`action_show_help_panel` mounts it only when it is absent — it is not a
toggle, so `?` bound to it opens the panel and can never close it (measured:
a second `?` leaves exactly one panel). Give the app a two-line toggle
instead of binding the raw action:

```python
class KeysApp(App[None]):
    BINDINGS = [Binding("question_mark", "toggle_help_panel", "Keys")]

    def action_toggle_help_panel(self) -> None:
        if self.screen.query(HelpPanel):
            self.action_hide_help_panel()
        else:
            self.action_show_help_panel()
```

`?` that opens a screen is a second navigation model; `?` that cannot close
the panel is a dead key.

The panel is generated from the focused widget's bindings plus the app's, so
it cannot drift from the truth — as long as you put keys in `BINDINGS`
instead of handling them in `on_key`.

Its upper half is the focused widget's `HELP`: a **class variable** holding
Markdown, shown only when the widget sets one. Give a non-obvious widget a
one-line `HELP` and the panel explains it; leave it unset and the panel shows
the keys alone.

```python
class TargetList(OptionList):
    HELP = "Disks are listed by identity. `/dev/sdX` is a bus number."
```

`on_key` is for *answers*, not navigation:

```python
def on_key(self, event: events.Key) -> None:
    if event.key == "y":
        event.stop()          # do not also let "y" reach anything else
        self._decide("y")     # the screen's own handler
```

`event.key` is the name (`"y"`, `"enter"`), `event.character` the printable
character or `None`. Stop the event when you consume it; otherwise the focused
widget sees it too.

## Accessibility: what a terminal can and cannot give you

**There is no screen-reader support in Textual.** It is listed on the roadmap
("Accessibility", "Integration with screen readers"), not implemented. Do not
claim it, and do not design a flow that only works if it existed.

What you can and must do:

1. **Contrast from the theme.** `$text` is defined to be legible on
   `$background`, `$surface` and `$panel`; `$text-muted` is the faded
   variant. A hex colour of your own has no such guarantee, and the user's
   terminal may be light, dark, or 16-colour.
2. **Never colour-only.** Every colour is paired with a word, a shape or a
   weight:

   ```css
   #status.bad  { color: $text-error; text-style: bold; }
   ```

   The rule in practice: the string itself says `FAILED` / `BLOCKED` /
   `ok`, and the colour is a second signal for people who can see it.
3. **Focus is visible by shape, not just colour.** Defaults already use a
   brighter border *and* a bold cursor row for lists. For a panel that has
   no list, change the border glyph:

   ```css
   #panel        { border: solid $border-blurred; }
   #panel:focus  { border: double $border; }
   ```

   `solid` and `double` are both one cell wide, so the layout does not move
   (measured: height stays 3 for a one-line content). `tall` and `thick` also
   work but read as different weights rather than different shapes.
4. **Reduced motion** is a global switch: `TEXTUAL_ANIMATIONS=none` in the
   environment before `import textual`, or `app.animation_level = "none"`
   after construction. No per-widget opt-out exists and TCSS has no
   `prefers-reduced-motion`.
5. **Monochrome is a real mode.** With `NO_COLOR` set in the environment the
   app runs without colour (`app.no_color` is `True`, verified) and the
   `:nocolor` pseudo-class matches. That is the terminal equivalent of a
   colour-blind check: run the screen with `NO_COLOR=1` once and confirm the
   words still carry every state. If a status is only readable in colour,
   `:nocolor` is where you add the word.

   ```css
   #status.bad:nocolor { text-style: bold; }
   ```

6. **No mouse.** A serial console has no pointer. Anything that only works on
   `click` or `hover` does not work. `Button` and `Input` are fine because
   they are focusable and answer keys; a `Static` with `@click` metadata is
   not.
7. **Text, not glyphs you cannot verify.** Box drawing and block characters
   depend on the console font (the VGA console is less capable than a
   terminal emulator — see the Linux Console page). Headings written as
   `== Choose the target` survive every font; a layout made of box characters
   does not.
8. **Line length.** 78 cells of content, wrap the rest. `RichLog(wrap=True)`
   and `text-wrap: wrap` are the two places this is decided.

## Anti-patterns

| don't | why | do |
|---|---|---|
| a key that is only in the code, not in `BINDINGS` | footer and help panel lie | bind it, `show=False` if noisy |
| two screens defining the same key differently | muscle memory becomes a hazard | one app-wide meaning per key |
| `priority=True` on a screen key | steals the key from every focused widget | priority only for the exit |
| `on_key` for navigation | help panel cannot list it | `BINDINGS` |
| `check_action` omitted, action silently returns | user presses a key forever | return `None`; it greys out |
| focus moved in `on_mount` of every widget | last one wins, order is accidental | `AUTO_FOCUS` or one `focus()` |
| typing required for a choice | 115200 baud echoes every character | list + Enter |
| colour as the only difference between ok and failed | unreadable in mono/colour-blind | a status word |

## Sources

- <https://textual.textualize.io/guide/actions/> (action methods, bindings, namespaces, dynamic actions)
- <https://textual.textualize.io/guide/input/> (key events, focus, bindings, priority, mouse)
- <https://textual.textualize.io/guide/widgets/> (focus & keybindings, `can_focus`)
- <https://textual.textualize.io/guide/screens/> (screen stack, modal, `AUTO_FOCUS`)
- <https://textual.textualize.io/guide/command_palette/> (`Ctrl+P`, fuzzy search, text input)
- <https://textual.textualize.io/guide/design/> (text legibility, `$text`, `$text-muted`, `$text-disabled`)
- <https://textual.textualize.io/guide/animation/> (`TEXTUAL_ANIMATIONS`, levels)
- <https://textual.textualize.io/api/filter/> (monochrome mode when `NO_COLOR` is set)
- <https://textual.textualize.io/api/binding/>, <https://textual.textualize.io/api/screen/>, <https://textual.textualize.io/api/app/>
- <https://textual.textualize.io/events/key/>, <https://textual.textualize.io/FAQ/> (which key combinations reach the app)
- <https://textual.textualize.io/linux-console/> (console font capability)
- <https://textual.textualize.io/roadmap/> (accessibility and screen readers are planned, not present)
