# Hoff

**A minimal, fast, completely offline TODO and quick-note app — in your browser or your terminal.**

Hoff keeps your tasks and reminders as clean, editable text rows right in your browser. Jot down short notes, press `Enter` for the next one, and check items off to dismiss them neatly to the bottom of the list.

No accounts, no backend, no build step, and **zero network requests** — everything stays strictly in your browser's `localStorage`.

Prefer the terminal? Hoff also ships a **TUI version** (Python + Textual) with the same features — run `./hoff-tui.sh`. See [Terminal Version (TUI)](#terminal-version-tui).

![Hoff main interface](hoff1.png)

![Hoff remove tasks dialog](hoff3.png)

![Hoff info dialog](hoff2.png)

---

## Features

- **Quick Note Entry** — Every task is a live, auto-expanding text input designed for shortform reminders, keywords, or multi-line notes (`Shift + Enter`).
- **Dismiss on Check** — Checking a task marks it done, dims it cleanly, and moves it below a subtle divider beneath your active tasks. Unchecking brings it right back to the top.
- **Important Highlighting** — End any active task with `!` to highlight it with an accent border.
- **Live Multi-Word Filter** — Filter tasks in real time by typing one or more space-separated words. Matches against both task text and relative timestamps (e.g. `hours`, `days`, `empty`).
- **Sort by Content** — Click **Sort** to order active tasks alphabetically (case insensitive), so tasks sharing a prefix like `todo: ` are grouped together. Done tasks are left as they are.
- **Bump to Top (`↑`)** — Refresh a task's timestamp and bump it back to the top of its section.
- **Timestamps & Hover Dates** — Each task displays a live relative time (`Just Now`, `7 minutes ago`, `1.3 days ago`); hover any timestamp to see the exact formatted date and time.
- **Bulk Remove & Undo** — Open the **Remove** dialog to clear **Done**, **Active**, **Empty**, or **All** tasks (with live counts), or click **Undo** to restore your last removal.
- **Tab Counter** — The browser tab title automatically shows the number of active tasks: `Hoff (3)`.
- **100% Offline & Private** — Plain HTML, CSS, and vanilla JavaScript with zero network calls and no external dependencies.

---

## Controls & Shortcuts

| Action | Control / Shortcut |
| :--- | :--- |
| Add a new task | **Add** button or `Enter` |
| Insert a newline inside a task | `Shift + Enter` |
| Move between filter and visible tasks | `↑` / `↓` or `Tab` / `Shift + Tab` |
| Mark task as done / active | Checkbox on the left of each task |
| Remove a single task | `×` button on the right of each task |
| Bump task to the top of its section | `↑` button on the right of each task |
| Sort active tasks alphabetically | **Sort** button |
| Bulk remove or undo last removal | **Remove** button |
| Filter tasks | **Filter** box |
| Clear filter / close dialogs | `Escape` |
| Highlight an active task as important | End the task text with `!` |

---

## Usage

Hoff requires no server or build step. Clone or download the repository and open `index.html` directly in any modern web browser:

```sh
git clone https://github.com/madprops/hoff.git
cd hoff
```

Then open `index.html` in your browser (or bookmark it as a pinned tab / start page).

If you prefer serving it over HTTP locally:

```sh
python3 -m http.server 8000
```

---

## Terminal Version (TUI)

A Python + [Textual](https://textual.textualize.io/) port lives in `tui/`, with the same features (add, check, important `!`, filter, sort, bump, bulk remove & undo, timestamps, active count in the footer and terminal title).

```sh
./hoff-tui.sh                      # launcher: uses nix if present, else python3 + textual
ln -s "$PWD/hoff-tui.sh" ~/.local/bin/hoff   # optional: run it as `hoff` from anywhere
nix run github:madprops/hoff      # or, from a checkout: nix run .
nix develop                        # dev shell, then: python -m hoff_tui
```

Without Nix: `pip install ./tui && hoff`.

Tasks are saved to `$XDG_DATA_HOME/hoff/tasks.json` (override with `--file` or `$HOFF_FILE`), using the same JSON format as the web version's `tasks_v2` localStorage key, so you can copy data between them.

If the file is changed by another running instance (or an editor), Hoff reloads it and keeps any edit you were typing. If the file can't be read or isn't valid JSON, Hoff refuses to start instead of replacing it.

Tests for the storage logic: `cd tui && python -m pytest tests` (needs `pytest`).

| Action | Shortcut |
| :--- | :--- |
| Add a new task | `Enter` / `Ctrl+N` |
| Insert a newline | `Shift+Enter`, `Alt+Enter` or `Ctrl+J` |
| Move between filter and tasks | `↑` / `↓` or `Tab` / `Shift+Tab` |
| Mark focused task done / active | `Ctrl+Space` (or click `[ ]`) |
| Bump focused task | `Ctrl+B` (or click `↑`) |
| Remove focused task | `Ctrl+R` (or click `×`) |
| Remove dialog (bulk / undo) | `Ctrl+G` |
| Sort active tasks | `Ctrl+O` |
| Focus filter | `Ctrl+F` |
| Info | `F1` |
| Clear filter / close dialogs | `Escape` |
| Quit | `Ctrl+Q` |

---

## Storage & Privacy

- All tasks are stored locally in your browser under the `localStorage` key `tasks_v2`.
- Hoff makes **no network requests** of any kind and loads no remote fonts, scripts, or analytics.
- Note that because `localStorage` is scoped by origin/file path, opening `index.html` from a different path or local port will have its own separate task list.

---

## Development

JavaScript files in `js/main/` are linted with ESLint (`eslint.config.mjs`):

```sh
npm run lint js/main/*.js
# or
./utils/check.sh
```

---

## License

Hoff — both the web app and the TUI in `tui/` — is free and open-source software licensed under the **GNU General Public License v3.0** (GPL-3.0-or-later) — see [LICENSE](LICENSE) for full details.
