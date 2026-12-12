# Agent Guidelines

## Project Layout

Hoff is a minimal, offline TODO / quick-note app in two versions that share features and data format:

- **Web app** — plain HTML, CSS and vanilla JavaScript. No build step, no backend, no network requests, no runtime dependencies. Open `index.html` directly.
  - `index.html` — page markup and the `<script>` load order.
  - `css/style.css` — all styles; colors and sizes are CSS variables on `:root`.
  - `js/main/` — the app, split across files that all extend the global `App` object: `tasks.js` (load/save, rendering, row actions, filter, sort), `input.js` (mouse/keyboard handling, cross-tab `storage` sync), `popups.js` (alerts, dialogs, remove/undo, info), `utils.js` (localStorage and small helpers).
  - `js/libs/` — small standalone libraries copied in (`dom.js` for DOM queries/events, `dateformat.js`). They're excluded from linting; leave them alone unless the task is about them.
- **TUI** — Python + [Textual](https://textual.textualize.io/) port in `tui/`.
  - `tui/hoff_tui/app.py` — widgets, screens, popups, the Textual `CSS` string and `HoffApp`; `main()` parses the `--file` flag.
  - `tui/hoff_tui/store.py` — display-free logic: the `Task` dataclass, loading/saving the JSON file, file stamps for reload-on-change, undo merge (`restore_removed`), `timeago`, sort keys.
  - `tui/tests/` — pytest tests for `store.py`.
- `hoff-tui.sh` — launcher (uses `nix run` if available, else `python3 -m hoff_tui`).
- `flake.nix` — Nix package, app and dev shell for the TUI.
- `utils/check.sh` / `utils/fix.sh` — ESLint over the web app's JS (excluding `js/libs/`).
- `tag.rb` — creates the next `v<commit count>` git tag.

## Project Notes

- **Keep both versions in sync.** A feature or behavior change in one usually belongs in the other too. If you only change one, say so in the summary and offer to port it.
- **Shared data format**: the TUI's `tasks.json` uses the same JSON as the web app's `tasks_v2` localStorage key, so data can be copied between them. Don't change the task fields or their meaning in one version without the other.
- **Never lose user data**: loading sanitizes entries and refuses to start on a broken file (TUI) rather than overwriting it; saving reports failures to the user. Keep it that way.
- **Web app**:
  - Stay dependency-free and offline: no CDNs, frameworks, bundlers or fetch calls.
  - New scripts must be added to `index.html` in the right load order.
  - Use colors and sizes from the CSS variables in `css/style.css`; don't hardcode them in rules.
  - Follow the ESLint style in `eslint.config.mjs`: 2-space indent, backtick strings, no semicolons, `let`/`const` (no `var`), always use braces, Stroustrup `else`.
- **TUI**:
  - Colors come from `HOFF_THEME` in `app.py` (matching the web palette) and Textual variables (`$primary`, `$surface`, ...) in the `CSS` string; don't hardcode colors in rules.
  - Keep testable logic in `store.py` (plain functions, data in → data out) and leave widgets to apply it.
  - The only runtime dependency is `textual`. When adding one, update `tui/pyproject.toml` (`dependencies`) and `flake.nix` (the package's `dependencies` and the dev shell's `withPackages` list).
- **Version bumps** touch `package.json`, `flake.nix`, `tui/pyproject.toml` and `tui/hoff_tui/__init__.py`.

## Naming Style

- Do **not** prefix "private" or internal helper functions with a leading underscore (e.g., write `def do_something():`, not `def _do_something():`).
- Avoid leading underscores on module-level helper variables/constants and attributes as well — use normal, descriptive names (except standard Python dunder methods like `__init__` or `__post_init__`, and Textual/library hooks that must be overridden by name, like `_on_key`).
- Web app functions are attached to `App` in snake_case (`App.show_tasks = () => {...}`).

## Vertical Spacing (Blank Lines)

Follow a strict structural rule for blank lines rather than grouping statements by logical relatedness. This applies to both Python and JavaScript (examples are in Python):

- **Keep consecutive single-line statements together** with no blank lines between them, even when they are logically unrelated.
- **Separate anything that spans multiple lines** from adjacent single-line statements and from other multi-line blocks with a blank line, even when they are logically related (do not add blank lines immediately after a block header or at the end of a block).
- This applies to **both** compound blocks (`if`/`else`, `for`, `while`, `try`/`except`, `with`) **and** single statements wrapped across multiple lines (e.g., multi-line function calls, assignments, or collection literals) — if a statement spans more than one line, treat it as a block.
- **Treat a leading comment and the code it describes as a block** — keep the comment directly attached to the code it describes (no blank line after the comment), and surround the whole comment + code unit with blank lines just like any other multi-line block. This applies to commented multi-line blocks as well as commented single-line statements:
  - A comment followed by a single-line statement forms a multi-line unit, so place a blank line before the comment and after the statement.
  - When a comment describes multiple consecutive single-line statements, keep those lines grouped directly under the comment, then add a blank line before unrelated statements that follow.
- **Exception for collection literals (lists, tuples, dicts, sets)**: do **not** add blank lines before comments or between multi-line items inside a collection literal — the formatter/linter removes empty lines between collection elements anyway, so keep elements and their comments compact inside the collection.

Example:

```python
some_action()
a = 5
x = len("something")

if a < 4:
    do_something()

b = 49
other_action()

# Leading comments belong to the block, so the blank line goes before the comment.
result = compute(
    a,
    b,
    flag=True,
)

c = result + 1

# A commented single line is also treated as a block.
limit = 10

d = c + limit

# Group consecutive lines together when the comment describes all of them.
prepare_input()
run_step()
save_output()

unrelated_action()

for x in some_list:
    x += 1

    if x > 4:
        print("ok")
    else:
        print("what")

    x += 2
    print(x)

items = [
    # Primary option
    make_item(
        name="first",
        enabled=True,
    ),
    # Fallback option (no blank line between items inside a collection)
    make_item(
        name="second",
        enabled=False,
    ),
]

something = 45
m = "another line"
```


## Comments

- Add clear, helpful comments whenever logic is complex, non-obvious, or hard to follow, explaining the intent or why an approach is used.
- When implementing new functions, include a brief comment or docstring describing what the function does.
- Avoid redundant comments that just restate obvious code; focus on making non-trivial behavior easy to understand at a glance.

## Testing

- TUI tests live in `tui/tests/` (pytest, plain `assert`s, one `test_<module>.py` per module). Run them from the dev shell: `cd tui && python -m pytest tests`. pytest is a development-only dependency: it isn't in `pyproject.toml` `dependencies`, and the nix dev shell doesn't include it yet either.
- When you add or change logic in `store.py` (or other display-free code), add or update tests in the same task. Bug fixes get a test that would have caught the bug.
- Tests must not create Textual apps or touch the user's real data: use `tmp_path` for files, never `$XDG_DATA_HOME/hoff` or `$HOFF_FILE`.
- Annotate test functions (`-> None`, `tmp_path: Path`).
- The web app has no automated tests; check changes by opening `index.html` in a browser. For TUI layout changes, a headless `App.run_test()` + `save_screenshot()` is a quick way to see the result without touching real data (pass a temp `path`).

## Linting & Checks

- Web: run `utils/check.sh` (ESLint) after changing JS; `utils/fix.sh` applies auto-fixes. Needs `npm install` once.
- TUI: there is no configured Python linter or type checker; keep code type-annotated and consistent with the existing style, and run the tests.

## Sanity Checks & Pushback

- If a request seems excessive, questionable, or would require a large refactor, heavy new dependencies, breaking changes, or anything otherwise drastic, **stop and warn the user first** instead of going straight ahead with it. Explain the tradeoffs, propose simpler alternatives if applicable, or ask clarifying questions to confirm before proceeding.
- Adding any dependency to the web app counts as drastic (it's meant to be zero-dependency).

## End-of-Task Summary

At the end of a task, after summarizing what was done:

- **Vibe check**: Add a short, honest note on how the changes felt — e.g. whether they came out clean, proper, useful, and well-fitted to the codebase, or if anything felt awkward, hacky, fragile, or odd.
- **Suggested follow-ups**: If something obvious was left out of the request (like porting a change to the other version), or an adjacent, useful piece can be done right away to round out the work, briefly suggest it at the end so nothing important gets missed.

## Readme

If something user-visible changed (features, shortcuts, controls, file locations, flags), update `README.md` — it has separate sections and shortcut tables for the web app and the TUI.

## Agents.md

Keep this file updated if you add, remove, or rename files, or move responsibilities between them.
