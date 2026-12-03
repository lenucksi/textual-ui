# The web bridge (textual-serve)

A browser view of a Textual app is not a second UI. It is the same `App`
class, in a subprocess, with its terminal replaced by a websocket. Everything
true about the TUI stays true; the differences are the ones below.

## What it actually is

- `textual-serve` is a **separate package**. textual 8.2.8 has no `serve`
  console script.
- `textual serve FILE:APP` comes from **textual-dev**, which drives
  textual-serve. Options verified in `textual-dev` 1.8.0's CLI:
  `-h/--host` (default `localhost`), `-p/--port` (default `8000`),
  `-t/--title` (default `"Textual App"`), `-u/--url` (public URL behind a
  proxy), `-c/--command` (treat the argument as a shell command rather than a
  file or module), `--dev`.
- The `Server` class is the library form:
  `Server(command, host="localhost", port=8000, title=None, public_url=None,
  statics_path="./static", templates_path="./templates")`, then
  `.serve(debug=False)`. Both path defaults are relative to the *textual-serve
  package directory*, not to your working directory (measured: an argument of
  `"my/static"` resolves inside `site-packages/textual_serve/`), which is how
  the defaults find the files shipped with the package and why a custom
  relative path lands somewhere unexpected.
- Browsing to the URL opens a websocket. **For every websocket connection the
  server starts a new `AppService`, which starts a new app subprocess**
  (`create_subprocess_shell(command)`). Two tabs are two apps.

## The environment the child gets

`AppService` copies the server's environment, then forces:

| variable | value | consequence |
|---|---|---|
| `TEXTUAL_DRIVER` | `textual.drivers.web_driver:WebDriver` | the app paints to the websocket |
| `TEXTUAL_FPS` | `60` | **your `TEXTUAL_FPS` is overwritten** |
| `TEXTUAL_COLOR_SYSTEM` | `truecolor` | 16-colour assumptions do not apply |
| `TERM_PROGRAM` | `textual` | |
| `COLUMNS` / `ROWS` | from the browser | a real `Resize` arrives |
| `TEXTUAL`, `TEXTUAL_LOG` | `debug,devtools`, `textual.log` | only with `--dev` |

So a "web profile" may set animations and colours through the environment
that is inherited, but must not try to control the frame rate: textual-serve
sets it. And a profile that relies on `TEXTUAL_FPS` for the serial console
must set it in the *launching* environment anyway — the constant is read at
import time in textual, not by textual-serve.

The initial size is 80x24 unless the browser says otherwise.

## The rules that follow

1. **Off by default.** A web view of a root installer is not a convenience
   feature. Start it explicitly (`--web`), never on start-up.
2. **Loopback only.** The default is `localhost`; keep it. Binding beyond
   loopback is a lab decision with a printed warning, because **there is no
   authentication** — anyone who reaches the port gets a root installer.
3. **One writer, enforced in the app.** Two connections are two processes.
   The disk lock is not a nicety of the bridge, it is what makes the bridge
   safe to offer at all. Refuse a second writer, from the core, with a
   sentence the screen can render.
4. **The URL is part of the UI.** Print it on the console and show it on the
   overview screen, from the address reader the app already has — not from a
   hard-coded `localhost` that is wrong on the machine under test.
5. **Keyboard first, still.** The browser has a mouse; the serial console does
   not. A flow that needs a click fails on a serial console.
6. **State does not survive a reload.** A page refresh is a new connection and
   a new process: back to the first screen. Do not design "resume where I
   was".
7. **No secrets in the URL.** No tokens, no passwords, no query string that
   identifies a machine. The URL is shown on a console and often shared.
8. **Resize is real.** The browser sends a size; assert both a narrow and a
   wide window, the same as for the terminal.
9. **Do not add a web stack.** No templates, no routes, no second state
   machine, no REST API. That is a new decision, not an extension of this
   one.
10. **Keep the web dependencies optional.** They are not part of the app's
    pinned set; the default install must run without them.

## Minimal wrapper

```python
from textual_serve.server import Server

Server("python3 -m myapp.tui --web", host="127.0.0.1", port=8000).serve()
```

The command is a **shell string** run in a subprocess: quote paths, and put
any environment the app needs in the server's own environment (it is copied
into the child), except the variables in the table above, which are
overwritten.

## Anti-patterns

| don't | why | do |
|---|---|---|
| `host="0.0.0.0"` by default | unauthenticated root installer on the LAN | `127.0.0.1`, explicit opt-in |
| starting the bridge automatically | a service nobody asked for | `--web`, printed and warned |
| a second App instance in the server process | two UIs, one state | the bridge already runs the real App |
| treating the browser as the primary UI | a serial console has no browser | keyboard flow is the truth |
| expecting `TEXTUAL_FPS` to win | textual-serve forces 60 | adjust animations, not FPS |
| persisting state across reloads | each connection is a new process | accept the restart |
| a browser-only "confirm" dialog | TUI has no such thing | `ModalScreen` in the App |

## Sources

- <https://github.com/Textualize/textual-serve> (`Server(command, host, port, title, public_url, statics_path, templates_path)`, default `localhost:8000`)
- <https://github.com/Textualize/textual-serve/blob/main/src/textual_serve/server.py> (`/ws` handler, one `AppService` per websocket, `base_path` for the two path defaults)
- <https://github.com/Textualize/textual-serve/blob/main/src/textual_serve/app_service.py> (child environment, `create_subprocess_shell`, forced `TEXTUAL_FPS=60`, `truecolor`, `COLUMNS`/`ROWS`)
- <https://github.com/Textualize/textual-dev/blob/main/src/textual_dev/cli.py> (`textual serve` options and defaults)
- <https://textual.textualize.io/guide/devtools/> (`textual run`, `textual console`)
