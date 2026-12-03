# textual-ui

An agent skill for building Textual (Python TUI) screens that a human operates
on a keyboard in a small terminal — and that a test or an agent can drive and
assert on without a human.

`SKILL.md` is the entry point. The five files under `references/` are the deep
dives it links to:

| file | what it covers |
|---|---|
| `references/layout-and-tcss.md` | sizing, grid, dock, layers, scroll, theming, 80x24 and resize |
| `references/widgets-and-data.md` | choosing a widget, formatting rows, empty/error text |
| `references/keyboard-focus-a11y.md` | bindings, focus order, help panel, contrast, no-mouse rules |
| `references/testing-and-agentization.md` | `run_test`/`Pilot`, headless assertions, screenshots, PTY |
| `references/web-bridge.md` | textual-serve, loopback, per-connection process, what never to expose |

## Verified against

**textual 8.2.8.** Signatures, defaults, widget and CSS facts were read from the
installed package, not from memory. The upstream docs
(`textual.textualize.io`, sitemap lastmod 2026-05-13) are older than 8.2.8;
where they disagree — e.g. `App.animation_level` described as a class
attribute — the installed package wins and the skill says so.

## How it was validated

- **API check.** Every class, method, parameter and default named in the skill
  was checked against the installed 8.2.8 package.
- **CSS parse.** Every TCSS snippet in the skill was parsed by Textual's own
  stylesheet parser; no snippet is illustrative-only.
- **Pilot probes.** The behaviours claimed were exercised headless:
  keys pressed, highlight moved, help panel mounted, modal dismissed, 80x24 and
  a resize checked, SVG exported.

## Explicitly not verified — do not claim these

- **Screen-reader output.** Textual 8.2.8 has no screen-reader support; it is a
  roadmap item. Accessibility advice in the skill means legible, operable
  without a mouse, and never colour-only.
- **The real baud cost of a full repaint.** The ~11.5 kB/s figure is
  arithmetic from 115200 bit/s, not a measurement on a live link.
- **Font coverage of box-drawing characters on a VGA console.** The skill
  therefore tells you to write headings as text (`== Choose the target`)
  rather than build layouts from glyphs.

## Install

The skill is a directory with a `SKILL.md` whose frontmatter `name` matches the
directory name. Copy the directory as a whole; the `references/` paths inside
`SKILL.md` are relative to it.

**OpenCode** — global, available in every project:

```sh
cp -r textual-ui ~/.config/opencode/skills/textual-ui
```

or per project: `<project>/.opencode/skills/textual-ui/`.

**Claude (Claude Code)** — personal:

```sh
cp -r textual-ui ~/.claude/skills/textual-ui
```

or per project: `<project>/.claude/skills/textual-ui/`.

Restart the client (or reload skills) after copying; the skill is discovered by
scanning those directories, not by configuration.

## Not affiliated with Textualize

This is an independent write-up of how to use Textual; it is not affiliated
with, endorsed by, or published by Textualize.io, the authors of Textual.
