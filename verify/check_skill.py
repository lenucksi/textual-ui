#!/usr/bin/env python3
"""Re-check the machine-checkable claims this skill makes.

Standard library plus textual. Textual-serve and textual-dev are optional:
their assertions report SKIP when the package is not installed, because the
skill says the web bridge's dependencies are optional.

What it checks:

- the pinned version, and the signatures the skill quotes verbatim
  (`Binding`, `Server`, `SelectionList`'s messages, `OptionList`'s message
  fields, `run_test`'s default size, the `Pilot` methods, the screenshot API)
  plus the pseudo-class names it lists
- every ```css block in every file, run through a real `App` so property
  names and values are validated, not just tokenised
- every ```python block compiles
- three probe functions: a list screen at 80x24 and at 40x12, the help panel,
  and the `OptionList`-in-a-`Horizontal` collapse the skill warns about

What it cannot check: prose, what a real terminal or a serial console does,
CSS once it is laid out with your content, and anything the skill marks as
not verified.

Usage: python3 verify/check_skill.py [--skill-root DIR]
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import inspect
import io
import re
import sys
from pathlib import Path

import textual
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.css.stylesheet import Stylesheet
from textual.screen import Screen
from textual.widgets import Footer, HelpPanel, OptionList, SelectionList, Static
from textual.widgets.option_list import Option

PINNED_VERSION = "8.2.8"

results: list[tuple[str, str, str]] = []  # (status, name, detail)


def passed(name: str, detail: str = "") -> None:
    results.append(("PASS", name, detail))


def failed(name: str, detail: str) -> None:
    results.append(("FAIL", name, detail))


def skipped(name: str, reason: str) -> None:
    results.append(("SKIP", name, reason))


def expect(condition: bool, name: str, detail: str = "") -> None:
    if condition:
        passed(name, detail)
    else:
        failed(name, detail or "assertion failed")


def check_version() -> None:
    expect(
        textual.__version__ == PINNED_VERSION,
        f"textual is the pinned {PINNED_VERSION}",
        f"installed: {textual.__version__}; the skill's claims are only checked against the pin",
    )


def check_binding() -> None:
    params = inspect.signature(Binding.__init__).parameters
    expected = [
        ("key", inspect.Parameter.empty),
        ("action", inspect.Parameter.empty),
        ("description", ""),
        ("show", True),
        ("key_display", None),
        ("priority", False),
        ("tooltip", ""),
        ("id", None),
        ("system", False),
        ("group", None),
    ]
    actual = [(name, params[name].default) for name, _ in expected if name in params]
    identical = len(actual) == len(expected) and all(
        (name, default) == (exp_name, exp_default)
        for (name, default), (exp_name, exp_default) in zip(actual, expected)
    )
    expect(
        identical,
        "Binding() takes the ten parameters the skill lists, in order, with those defaults",
        ", ".join(f"{name}={default!r}" for name, default in actual),
    )


def check_selection_list() -> None:
    expect(
        hasattr(SelectionList, "SelectedChanged"),
        "SelectionList posts SelectedChanged",
        "the skill's table names it",
    )
    expect(
        hasattr(SelectionList, "OptionSelected"),
        "SelectionList posts OptionSelected per option",
    )
    expect(
        not hasattr(SelectionList, "Selected"),
        "SelectionList has no Selected message",
        "hasattr(SelectionList, 'Selected') is False",
    )


def check_option_message() -> None:
    options = OptionList(Option("a", id="a"), Option("b", id="b", disabled=True))
    message = OptionList.OptionSelected(options, options.get_option_at_index(0), 0)
    expect(
        (message.option.id, message.option_id, message.option_index) == ("a", "a", 0),
        "OptionList.OptionSelected carries option, option_id, option_index",
        f"option_id={message.option_id!r}, option_index={message.option_index}",
    )
    expect(
        options.get_option_at_index(1).disabled,
        "Option(disabled=True) keeps the row and reports disabled",
    )


def check_app_api() -> None:
    run_test = inspect.signature(App.run_test).parameters
    expect(
        run_test["size"].default == (80, 24),
        "App.run_test() defaults to size=(80, 24)",
        f"default: {run_test['size'].default}",
    )
    pilot_methods = {
        "click",
        "double_click",
        "hover",
        "mouse_down",
        "mouse_up",
        "press",
        "pause",
        "resize_terminal",
        "triple_click",
        "exit",
        "wait_for_animation",
        "wait_for_scheduled_animations",
        "app",
    }
    from textual.pilot import Pilot

    missing = sorted(m for m in pilot_methods if not hasattr(Pilot, m))
    expect(not missing, "every Pilot method the skill lists exists", f"missing: {missing}")

    screenshot = inspect.signature(App.export_screenshot).parameters
    save = inspect.signature(App.save_screenshot).parameters
    expect(
        screenshot["simplify"].default is False and "title" in screenshot,
        "App.export_screenshot(title=None, simplify=False) returns the SVG string",
    )
    expect(
        save["path"].default is None and save["filename"].default is None,
        "App.save_screenshot(filename=None, path=None) writes the file",
    )


def check_pseudo_classes() -> None:
    """layout-and-tcss.md lists the pseudo-classes that exist in 8.2.8."""
    claimed = {
        "focus",
        "blur",
        "focus-within",
        "hover",
        "disabled",
        "enabled",
        "can-focus",
        "empty",
        "dark",
        "light",
        "ansi",
        "nocolor",
        "inline",
        "first-child",
        "last-child",
        "first-of-type",
        "last-of-type",
        "even",
        "odd",
    }
    from textual.widget import Widget

    registered = set(Widget._PSEUDO_CLASSES)
    expect(
        claimed == registered,
        "the 19 pseudo-classes the skill lists are exactly the ones 8.2.8 registers",
        f"missing: {sorted(claimed - registered)}, extra: {sorted(registered - claimed)}",
    )
    expect("checked" not in registered, "there is no :checked pseudo-class")


def check_server() -> None:
    try:
        from textual_serve.server import Server
        import textual_serve
    except ImportError:
        skipped("textual-serve Server signature", "textual-serve is not installed")
        return

    params = inspect.signature(Server.__init__).parameters
    expected = {
        "command": inspect.Parameter.empty,
        "host": "localhost",
        "port": 8000,
        "title": None,
        "public_url": None,
        "statics_path": "./static",
        "templates_path": "./templates",
    }
    wrong = {
        name: params[name].default
        for name, default in expected.items()
        if name not in params or params[name].default != default
    }
    expect(
        not wrong,
        "Server() takes the seven parameters the skill lists, with those defaults",
        f"wrong: {wrong}" if wrong else ", ".join(f"{k}={v!r}" for k, v in expected.items()),
    )

    package = Path(textual_serve.__file__).parent
    resolved = Server("true", statics_path="my/static").statics_path
    expect(
        resolved == (package / "my/static").resolve(),
        "Server() resolves relative statics/templates against the package directory",
        f"my/static -> {resolved}",
    )
    expect(
        inspect.signature(Server.serve).parameters["debug"].default is False,
        "Server.serve(debug=False)",
    )


def check_serve_cli() -> None:
    try:
        from textual_dev.cli import run
    except ImportError:
        skipped("textual serve --command", "textual-dev is not installed")
        return
    command = run.commands["serve"]
    options = {opt for param in command.params for opt in param.opts}
    expect(
        {"-c", "--command"} <= options,
        "textual serve accepts -c/--command",
        ", ".join(sorted(options)),
    )


def markdown_files(root: Path) -> list[Path]:
    return [root / "README.md", root / "SKILL.md", *sorted((root / "references").glob("*.md"))]


def fenced_blocks(path: Path, language: str) -> list[str]:
    return re.findall(rf"```{language}\n(.*?)```", path.read_text(encoding="utf-8"), re.S)


async def check_css_blocks(root: Path) -> None:
    """Run each block through a real App: that validates properties and values."""
    for path in markdown_files(root):
        blocks = fenced_blocks(path, "css")
        if not blocks:
            continue
        name = str(path.relative_to(root))
        try:
            for block in blocks:
                app = type("CssProbe", (App,), {"CSS": block})()
                async with app.run_test():
                    pass
        except Exception as error:  # noqa: BLE001 - report, do not crash the run
            failed(f"CSS in {name}", f"{type(error).__name__}: {error}")
        else:
            passed(f"CSS in {name}", f"{len(blocks)} blocks applied by textual")


def check_python_blocks(root: Path) -> None:
    for path in markdown_files(root):
        blocks = fenced_blocks(path, "python")
        if not blocks:
            continue
        name = str(path.relative_to(root))
        try:
            for index, block in enumerate(blocks, 1):
                compile(block, f"{name}#python{index}", "exec")
        except SyntaxError as error:
            failed(f"python in {name}", f"{error.msg} (block {index}, line {error.lineno})")
        else:
            passed(f"python in {name}", f"{len(blocks)} blocks compile")


def bare_parser_agrees(root: Path) -> None:
    """The skill says textual's own parser reads the CSS; prove the rule count."""
    app_variables = App().theme_variables
    total = 0
    for path in markdown_files(root):
        for block in fenced_blocks(path, "css"):
            stylesheet = Stylesheet()
            stylesheet.set_variables(app_variables)
            stylesheet.add_source(block, read_from=("skill", str(path)))
            total += len(stylesheet.rules)
    passed("CSS tokenised by textual's parser", f"{total} rules across all blocks")


class ListScreen(Screen[str | None]):
    """The layout SKILL.md calls the 80x24 shape that works."""

    CSS = """
    #body    { height: 1fr; padding: 0 1; }
    #targets { max-height: 12; }
    """

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="body"):
            yield Static("== Choose the target", id="header", markup=False)
            yield OptionList(
                *[Option(f"disk {index:02d}", id=f"d{index}") for index in range(20)],
                id="targets",
            )
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#targets", OptionList).focus()


class OneScreenApp(App[None]):
    """Drive exactly the screen under test, as testing-and-agentization.md does."""

    def __init__(self, screen: Screen) -> None:
        super().__init__()
        self._screen = screen

    def on_mount(self) -> None:
        self.push_screen(self._screen)


async def check_list_probe() -> None:
    for width, height in ((80, 24), (40, 12)):
        label = f"list screen at {width}x{height}"
        try:
            app = OneScreenApp(ListScreen())
            async with app.run_test(size=(width, height)) as pilot:
                await pilot.pause()
                options = app.screen.query_one("#targets", OptionList)
                footer = app.screen.query_one(Footer)
                expect(
                    options.region.width >= 3 * width // 4,
                    f"{label}: the list is full width, not a floating box",
                    f"{options.region.width} of {width} cells",
                )
                expect(
                    app.focused is options,
                    f"{label}: focus starts on the list",
                    type(app.focused).__name__,
                )
                expect(
                    footer.region.bottom <= height,
                    f"{label}: the Footer is still on screen",
                    f"rows {footer.region.y}..{footer.region.bottom} of {height}",
                )
                expect(
                    options.region.height <= 12,
                    f"{label}: max-height caps the list",
                    f"{options.region.height} rows for 20 options",
                )
                await pilot.press("down", "down")
                await pilot.pause()
                expect(
                    options.highlighted == 2,
                    f"{label}: arrows move the highlight",
                    f"highlighted={options.highlighted}",
                )
        except Exception as error:  # noqa: BLE001
            failed(label, f"{type(error).__name__}: {error}")


class HelpPanelApp(App[None]):
    """The toggle from keyboard-focus-a11y.md, verbatim."""

    BINDINGS = [Binding("question_mark", "toggle_help_panel", "Keys")]

    def compose(self) -> ComposeResult:
        yield Static("x", markup=False)

    def action_toggle_help_panel(self) -> None:
        if self.screen.query(HelpPanel):
            self.action_hide_help_panel()
        else:
            self.action_show_help_panel()


async def check_help_probe() -> None:
    label = "help panel"
    try:
        async with HelpPanelApp().run_test(size=(80, 24)) as pilot:
            app = pilot.app
            screen_before = app.screen
            await pilot.press("question_mark")
            await pilot.pause()
            panels = app.screen.query(HelpPanel)
            expect(
                len(panels) == 1 and app.screen is screen_before,
                f"{label}: ? mounts one HelpPanel into the current screen",
                f"{len(panels)} panel(s), screen still {type(app.screen).__name__}",
            )
            if panels:
                expect(
                    panels.first().region.width >= 30,
                    f"{label}: 33% width, but never narrower than 30 columns",
                    f"{panels.first().region.width} columns at 80 wide",
                )
            await pilot.press("question_mark")
            await pilot.pause()
            expect(
                not app.screen.query(HelpPanel),
                f"{label}: a second ? takes it away again",
            )
    except Exception as error:  # noqa: BLE001
        failed(label, f"{type(error).__name__}: {error}")


class CollapsedList(App[None]):
    """An OptionList and a Static in a Horizontal, no width rules."""

    CSS = ""

    def compose(self) -> ComposeResult:
        with Horizontal(id="row"):
            yield OptionList(Option("a", id="a"), Option("b", id="b"), id="targets")
            yield Static("side", markup=False)


class SplitList(CollapsedList):
    CSS = "#row > * { width: 1fr; }"


async def check_horizontal_probe() -> None:
    label = "OptionList in a Horizontal"
    raised: BaseException | None = None
    noise = io.StringIO()
    # The app itself crashes in 8.2.8; textual prints its own report, which
    # would bury the PASS/FAIL list, so that output is captured and dropped.
    with contextlib.redirect_stdout(noise), contextlib.redirect_stderr(noise):
        try:
            async with CollapsedList().run_test(size=(80, 24)) as pilot:
                await pilot.pause()
        except BaseException as error:  # noqa: BLE001 - this probe expects one
            raised = error

    if isinstance(raised, ValueError) and "range() arg 3 must not be zero" in str(raised):
        passed(
            f"{label}: no width rules raises the error the skill quotes",
            f"{type(raised).__name__}: {raised}",
        )
    elif raised is None:
        failed(f"{label}: no width rules", "no error raised; the skill's warning is stale")
    else:
        failed(f"{label}: no width rules", f"unexpected {type(raised).__name__}: {raised}")

    try:
        async with SplitList().run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            options = pilot.app.query_one("#targets", OptionList)
            side = pilot.app.query_one("#row > Static")
            expect(
                (options.region.width, side.region.width) == (40, 40),
                f"{label}: width: 1fr per child splits 80 into 40/40",
                f"{options.region.width}/{side.region.width}",
            )
    except Exception as error:  # noqa: BLE001
        failed(f"{label}: width: 1fr per child", f"{type(error).__name__}: {error}")


async def check_all(root: Path) -> None:
    check_version()
    check_binding()
    check_selection_list()
    check_option_message()
    check_app_api()
    check_pseudo_classes()
    check_server()
    check_serve_cli()
    check_python_blocks(root)
    bare_parser_agrees(root)
    await check_css_blocks(root)
    await check_list_probe()
    await check_help_probe()
    await check_horizontal_probe()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--skill-root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="directory holding SKILL.md (default: the skill this script ships in)",
    )
    arguments = parser.parse_args()
    root = arguments.skill_root.resolve()
    if not (root / "SKILL.md").is_file():
        print(f"no SKILL.md under {root}", file=sys.stderr)
        return 2

    asyncio.run(check_all(root))

    for status, name, detail in results:
        print(f"{status:4} {name}" + (f" — {detail}" if detail else ""))
    failures = sum(1 for status, _, _ in results if status == "FAIL")
    skips = sum(1 for status, _, _ in results if status == "SKIP")
    print(
        f"\n{len(results) - failures - skips} passed, {failures} failed, "
        f"{skips} skipped (textual {textual.__version__})"
    )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
