# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) Hoff contributors. See LICENSE at the repository root.
"""Hoff TUI — a terminal version of the Hoff TODO / quick-note app."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.screen import ModalScreen, Screen
from textual.theme import Theme
from textual.timer import Timer
from textual.widget import Widget
from textual.widgets import Button, Footer, Input, Static, TextArea

from . import store
from .store import Task

NAME = "Hoff"

HOFF_THEME = Theme(
    name="hoff",
    primary="#5b6994",
    secondary="#7fcfff",
    accent="#7fcfff",
    foreground="#f5f6fa",
    background="#474a53",
    surface="#696b86",
    panel="#5b5d70",
    success="#7fcfff",
    warning="#e0c47a",
    error="#e07a7a",
    dark=True,
)


# Messages
class TaskAction(Message):
    """A row-level action: toggle, remove or bump."""

    def __init__(self, task_id: str, kind: str) -> None:
        self.task_id = task_id
        self.kind = kind
        super().__init__()


class AddRequested(Message):
    pass


class MoveRequested(Message):
    def __init__(self, direction: str) -> None:
        self.direction = direction
        super().__init__()


# Widgets
class TaskInput(TextArea):
    """Auto-growing task text. Enter adds a task, Shift/Alt+Enter or Ctrl+J
    inserts a newline, and Up/Down on an edge line move between inputs."""

    def __init__(self, task: Task) -> None:
        super().__init__(
            task.text,
            soft_wrap=True,
            tab_behavior="focus",
            show_line_numbers=False,
            highlight_cursor_line=False,
            compact=True,
            placeholder="Write something here",
        )

        self.task_id = task.id

    def on_edge(self, direction: str) -> bool:
        """Whether the cursor is on the first/last visual (wrapped) line."""

        try:
            wrapped = self.wrapped_document
            y = wrapped.location_to_offset(self.cursor_location).y

            if direction == "up":
                return y <= 0

            return y >= wrapped.height - 1
        except Exception:
            row = self.cursor_location[0]

            if direction == "up":
                return row == 0

            return row >= self.document.line_count - 1

    async def _on_key(self, event: events.Key) -> None:
        """Intercept Enter/newline keys and edge Up/Down before TextArea handles them."""
        key = event.key

        if key in ("shift+enter", "alt+enter", "ctrl+j"):
            event.stop()
            event.prevent_default()
            self.insert("\n")
            return

        if key == "enter":
            event.stop()
            event.prevent_default()
            self.post_message(AddRequested())
            return

        if key in ("up", "down") and self.on_edge(key):
            event.stop()
            event.prevent_default()
            self.post_message(MoveRequested(key))
            return

        await super()._on_key(event)


class RowButton(Static):
    """A small clickable glyph inside a task row."""

    def __init__(self, label: str, kind: str, task_id: str) -> None:
        super().__init__(label, classes=f"row_button {kind}", markup=False)
        self.kind = kind
        self.task_id = task_id

    def on_click(self, event: events.Click) -> None:
        event.stop()
        self.post_message(TaskAction(self.task_id, self.kind))


class TaskRow(Vertical):
    def __init__(self, task: Task) -> None:
        super().__init__(classes="task")
        self.task_data = task
        self.info = Static("", classes="task_info", markup=False)
        self.check = RowButton("[ ]", "check", task.id)
        self.input = TaskInput(task)
        self.remove_btn = RowButton("×", "remove", task.id)
        self.bump_btn = RowButton("↑", "bump", task.id)

    def compose(self) -> ComposeResult:
        yield self.info

        with Horizontal(classes="task_bottom"):
            yield self.check
            yield self.input
            yield self.remove_btn
            yield self.bump_btn

    def on_mount(self) -> None:
        self.refresh_state()

    def on_click(self, event: events.Click) -> None:
        # Row buttons stop their own clicks, and the input focuses itself
        if event.widget is not self.input:
            event.stop()
            self.input.focus()

    def refresh_info(self) -> None:
        """Update the relative timestamp."""
        task = self.task_data
        self.info.update(store.info_text(task))

    def refresh_state(self) -> None:
        """Sync done/checkbox/important/timestamp visuals with the task data."""
        task = self.task_data
        self.set_class(task.done, "done")
        self.check.update("[x]" if task.done else "[ ]")
        self.refresh_important()
        self.refresh_info()

    def refresh_important(self) -> None:
        """Highlight active tasks whose text ends with "!"."""
        text = self.input.text.strip()
        self.input.set_class(not self.task_data.done and text.endswith("!"), "important")

    def info_plain(self) -> str:
        return store.info_text(self.task_data)


# Popups
class Popup(ModalScreen):
    BINDINGS = [Binding("escape", "close", "Close", show=False)]

    def action_close(self) -> None:
        self.dismiss(None)

    def on_click(self, event: events.Click) -> None:
        # Clicking outside the popup container closes it
        if event.widget is self:
            self.dismiss(None)


class AlertPopup(Popup):
    def __init__(self, message: str) -> None:
        super().__init__()
        self.message = message

    def compose(self) -> ComposeResult:
        with Vertical(classes="popup_container"):
            yield Static(self.message, classes="popup_message", markup=False)
            yield Button("Close", id="close", classes="button_2")

    def on_mount(self) -> None:
        self.query_one("#close").focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(None)


class DialogPopup(Popup):
    """A message and a row of buttons: (label, key, secondary, disabled)."""

    BINDINGS = [
        Binding("left", "app.focus_previous", show=False),
        Binding("right", "app.focus_next", show=False),
    ]

    def __init__(self, message: str, buttons: list[tuple[str, str, bool, bool]]) -> None:
        super().__init__()
        self.message = message
        self.buttons = buttons

    def compose(self) -> ComposeResult:
        with Vertical(classes="popup_container"):
            yield Static(self.message, classes="popup_message dialog_title")

            with Horizontal(classes="dialog_buttons"):
                for label, key, secondary, disabled in self.buttons:
                    yield Button(
                        label,
                        id=f"btn_{key}",
                        classes="button_2" if secondary else "",
                        disabled=disabled,
                    )

    def on_mount(self) -> None:
        for button in self.query(Button):
            if not button.disabled:
                button.focus()
                break

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss((event.button.id or "").removeprefix("btn_"))


# Main screen
class MainScreen(Screen):
    BINDINGS = [
        Binding("ctrl+n", "add_task", "Add", priority=True),
        Binding("enter", "add_task", "Add", show=False),
        # Terminals without CSI u send Ctrl+Space as NUL (ctrl+@)
        Binding("ctrl+space", "toggle_task", "Done", priority=True),
        Binding("ctrl+@", "toggle_task", "Done", show=False, priority=True),
        Binding("ctrl+b", "bump_task", "Bump", priority=True),
        Binding("ctrl+r", "remove_task", "Del", priority=True),
        Binding("ctrl+g", "remove_dialog", "Remove", priority=True),
        Binding("ctrl+o", "sort", "Sort", priority=True),
        Binding("ctrl+f", "focus_filter", "Filter", priority=True),
        Binding("f1", "info", "Info", priority=True),
        Binding("tab", "move('down')", show=False, priority=True),
        Binding("shift+tab", "move('up')", show=False, priority=True),
        Binding("up", "move('up')", show=False),
        Binding("down", "move('down')", show=False),
        Binding("escape", "escape", show=False),
        Binding("ctrl+q", "app.quit", "Quit", priority=True),
    ]

    def compose(self) -> ComposeResult:
        with Horizontal(id="top"):
            yield Button("Add", id="add_button")
            yield Button("Remove", id="remove_button")
            yield Button("Sort", id="sort_button")
            yield Button("Info", id="info_button")
            yield Input(placeholder="Filter", id="filter")

        yield VerticalScroll(id="tasks")
        yield Static("No matching tasks (click to clear)", id="empty_filter")

        # The footer shares its line with the active task count on the right
        with Horizontal(id="bottom"):
            yield Footer(compact=True)
            yield Static("", id="count")

    async def on_mount(self) -> None:
        for button in self.query("#top Button"):
            button.can_focus = False

        # Clicking empty space in the list shouldn't steal focus from inputs
        self.query_one("#tasks").can_focus = False

        await self.app.start()

    def on_key(self, event: events.Key) -> None:
        # Typing with nothing focused jumps to the first input
        if self.focused is None and event.is_printable:
            self.app.focus_first()

    def on_click(self, event: events.Click) -> None:
        if event.widget is not None and event.widget.id == "empty_filter":
            event.stop()
            self.app.clear_filter()
            self.app.focus_first()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        app: HoffApp = self.app  # type: ignore[assignment]
        bid = event.button.id

        if bid == "add_button":
            app.add_task()
        elif bid == "remove_button":
            app.remove_tasks_dialog()
        elif bid == "sort_button":
            app.sort_by_content()
        elif bid == "info_button":
            app.show_info()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "filter":
            self.app.schedule_filter()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "filter":
            event.stop()
            self.app.focus_first()

    # Actions just forward to the app
    def action_add_task(self) -> None:
        self.app.add_task()

    def action_toggle_task(self) -> None:
        self.app.act_on_focused("check")

    def action_bump_task(self) -> None:
        self.app.act_on_focused("bump")

    def action_remove_task(self) -> None:
        self.app.act_on_focused("remove")

    def action_remove_dialog(self) -> None:
        self.app.remove_tasks_dialog()

    def action_sort(self) -> None:
        self.app.sort_by_content()

    def action_focus_filter(self) -> None:
        self.query_one("#filter", Input).focus()

    def action_info(self) -> None:
        self.app.show_info()

    def action_move(self, direction: str) -> None:
        self.app.move_input(direction)

    def action_escape(self) -> None:
        app: HoffApp = self.app  # type: ignore[assignment]
        f = app.filter_input

        if app.filter_focused() or f.value != "":
            app.clear_filter()
            app.focus_first()


# App styles
CSS = """
Screen {
    background: $background;
    align-horizontal: center;
}

#top {
    height: 1;
    width: 100%;
    max-width: 80;
    margin: 1 1 0 1;
    align-horizontal: center;
}

#top Button {
    height: 1;
    min-width: 8;
    border: none;
    margin: 0 1 0 0;
    background: $primary;
    color: $foreground;
    text-style: bold;
}

#top Button:hover {
    background: $primary-lighten-1;
}

#top Button, .row_button, Popup Button, #empty_filter, Footer FooterKey {
    pointer: pointer;
}

TaskInput, #filter {
    pointer: text;
}

#empty_filter:hover {
    color: $foreground;
    text-style: underline;
}

.task_info:hover {
    color: $foreground 80%;
}

#filter {
    height: 1;
    width: 12;
    border: none;
    padding: 0 1;
    background: $surface;
    color: $foreground;
}

#filter:focus {
    width: 18;
    background: $surface-lighten-1;
}

#bottom {
    dock: bottom;
    height: 1;
    background: $footer-background;
}

#bottom Footer {
    dock: none;
    width: 1fr;
}

#count {
    width: auto;
    height: 1;
    padding: 0 1;
    color: $foreground 50%;
}

#tasks {
    width: 100%;
    max-width: 80;
    height: 1fr;
    padding: 0 1;
    scrollbar-size-vertical: 1;
}

.task {
    height: auto;
    margin-top: 1;
}

.task.divider {
    border-top: solid $foreground 15%;
    padding-top: 0;
}

.task_info {
    height: 1;
    width: 100%;
    /* Center over the text input: the checkbox takes 4 cells on the left, ×/↑ take 6 on the right */
    padding: 0 6 0 4;
    text-align: center;
    color: $foreground 58%;
}

.task_bottom {
    height: auto;
}

.row_button {
    width: auto;
    height: 1;
    padding: 0 1;
    color: $foreground 68%;
}

.row_button:hover {
    color: $foreground;
    background: $primary;
}

.row_button.check {
    padding: 0 1 0 0;
}

TaskInput {
    width: 1fr;
    height: auto;
    max-height: 15;
    padding: 0 1;
    border: none;
    border-left: outer $surface;
    background: $surface;
    color: $foreground;
}

TaskInput:focus {
    background: $surface-lighten-1;
    border: none;
    border-left: outer $surface-lighten-1;
}

TaskInput.important, TaskInput.important:focus {
    border-left: outer $accent;
}

TaskInput > .text-area--placeholder {
    color: $foreground 45%;
}

.task.done .task_info {
    color: $foreground 35%;
}

.task.done TaskInput {
    background: $panel;
    border-left: outer $panel;
    color: $foreground 55%;
}

.task.done TaskInput:focus {
    background: $panel-lighten-1;
    border-left: outer $panel-lighten-1;
    color: $foreground;
}

.task.done .row_button {
    color: $foreground 40%;
}

.task.done:hover .task_info {
    color: $foreground 58%;
}

.task.done:hover TaskInput {
    color: $foreground 85%;
}

.task.done:hover .row_button {
    color: $foreground 68%;
}

.task.done .row_button:hover {
    color: $foreground;
}

#empty_filter {
    display: none;
    width: 100%;
    max-width: 80;
    content-align: center top;
    color: $foreground 58%;
    height: 1fr;
}

#empty_filter.visible {
    display: block;
}

Popup {
    align: center middle;
    background: black 40%;
}

.popup_container {
    width: auto;
    max-width: 90%;
    height: auto;
    padding: 1 2;
    background: $panel;
    border: round $primary-lighten-2;
}

.popup_message {
    width: auto;
    margin: 0 0 1 0;
}

.dialog_title {
    width: 100%;
    content-align: center middle;
    text-style: bold;
}

.dialog_buttons {
    width: auto;
    height: auto;
}

Popup Button {
    margin: 0 1 0 0;
    min-width: 8;
    height: 1;
    border: none;
    background: $primary;
}

Popup Button:hover {
    background: $primary-lighten-1;
}

Popup Button.button_2:hover {
    background: $foreground 14%;
}

Popup Button:focus {
    background: $primary-lighten-2;
    text-style: bold;
}

Popup Button.button_2 {
    background: $foreground 6%;
}

Popup Button.button_2:focus {
    background: $foreground 20%;
}

Popup Button:disabled {
    opacity: 40%;
}

AlertPopup Button {
    width: 100%;
}
"""


# App
class HoffApp(App):
    CSS = CSS
    TITLE = NAME
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, path: Path, tasks: list[Task]) -> None:
        super().__init__()
        self.path = path
        self.tasks = tasks
        self.file_stamp = store.file_stamp(path)
        self.save_failed = False
        self.reload_failed = False
        self.rows: dict[str, TaskRow] = {}
        self.first_check = True
        self.tasks_backup: list[Task] | None = None
        self.backup_locked = False
        self.backup_timer: Timer | None = None
        self.filter_timer: Timer | None = None
        self.input_timer: Timer | None = None
        self.pending_input: TaskInput | None = None

    # ---- Setup -----------------------------------------------------------
    def get_default_screen(self) -> Screen:
        return MainScreen()

    def on_mount(self) -> None:
        self.register_theme(HOFF_THEME)
        self.theme = "hoff"

    async def start(self) -> None:
        """Build the UI once the main screen is composed (tasks are already loaded)."""
        await self.show_tasks()
        self.set_interval(20, self.update_infos)
        self.set_interval(1, self.check_file)
        self.update_title()

    async def action_quit(self) -> None:
        """Save any unsaved edit before quitting."""

        try:
            self.flush_active_input()
        except Exception:
            pass

        self.save_tasks()
        self.exit()

    # ---- Helpers ---------------------------------------------------------
    @property
    def main(self) -> MainScreen:
        return self.get_default_screen_instance()

    def get_default_screen_instance(self) -> MainScreen:
        """The main screen is always at the bottom of the screen stack."""
        return self.screen_stack[0]  # type: ignore[return-value]

    @property
    def container(self) -> VerticalScroll:
        return self.main.query_one("#tasks", VerticalScroll)

    @property
    def filter_input(self) -> Input:
        return self.main.query_one("#filter", Input)

    def save_tasks(self) -> None:
        """Write tasks to disk, warning once if saving starts failing."""
        ok = store.save_tasks(self.path, self.tasks)
        self.file_stamp = store.file_stamp(self.path)

        if not ok and not self.save_failed:
            self.notify(f"Could not save tasks to {self.path}", severity="error", timeout=10)

        self.save_failed = not ok

    def get_task(self, task_id: str) -> Task | None:
        for task in self.tasks:
            if task.id == task_id:
                return task

        return None

    def focused_widget(self) -> Widget | None:
        return self.main.focused

    def focused_row(self) -> TaskRow | None:
        widget = self.focused_widget()

        if isinstance(widget, TaskInput):
            return self.rows.get(widget.task_id)

        return None

    def input_focused(self) -> bool:
        return isinstance(self.focused_widget(), TaskInput)

    def filter_focused(self) -> bool:
        return self.focused_widget() is self.filter_input

    def visible_rows(self) -> list[TaskRow]:
        """Rows not hidden by the filter, in display order."""
        return [r for r in self.container.children if isinstance(r, TaskRow) and r.display]

    def focus_row(self, row: TaskRow | None) -> None:
        """Focus a row's input after the next refresh (it may not be mounted yet)."""

        if row is not None:
            self.call_after_refresh(self.focus_input_now, row.input)

    def focus_input_now(self, widget: TaskInput) -> None:
        if widget.is_attached:
            widget.focus()
            widget.scroll_visible()

    def focus_first(self) -> None:
        """Focus the first visible task, or the filter if none are visible."""
        rows = self.visible_rows()

        if rows:
            self.focus_row(rows[0])
        else:
            self.filter_input.focus()

    # ---- Rendering -------------------------------------------------------
    async def show_tasks(self, focus: bool = True) -> None:
        """Rebuild all rows from self.tasks (web: show_tasks).

        With focus=False the caller decides what to focus afterwards.
        """
        container = self.container
        await container.remove_children()
        self.rows = {}
        rows = []

        for task in reversed(self.tasks):
            row = TaskRow(task)
            self.rows[task.id] = row
            rows.append(row)

        if rows:
            await container.mount_all(rows)

        self.do_filter()
        self.check_first(focus)

    def reorder_rows(self) -> None:
        """Move existing row widgets to match the order of self.tasks."""
        container = self.container
        desired = [self.rows[t.id] for t in reversed(self.tasks) if t.id in self.rows]

        for i, row in enumerate(desired):
            children = container.children

            if i < len(children) and children[i] is not row:
                container.move_child(row, before=i)

        self.update_divider()

    def update_divider(self) -> None:
        """Draw a divider above the first done task that follows an active one."""
        prev_active = False

        for row in self.visible_rows():
            row.set_class(row.task_data.done and prev_active, "divider")
            prev_active = not row.task_data.done

        for row in self.container.children:
            if isinstance(row, TaskRow) and not row.display:
                row.remove_class("divider")

    def update_infos(self) -> None:
        for row in self.rows.values():
            row.refresh_info()

    def update_title(self) -> None:
        """Show the active task count in the footer and terminal title."""
        pending = sum(1 for t in self.tasks if t.is_active)
        title = f"{NAME} ({pending})"
        self.title = title
        count = f"{pending} task" if pending == 1 else f"{pending} tasks"

        try:
            self.main.query_one("#count", Static).update(count)
        except Exception:
            pass

        driver = getattr(self, "_driver", None)

        if driver is not None and not self.is_headless:
            try:
                driver.write(f"\x1b]2;{title}\x07")
            except Exception:
                pass

    # ---- Adding ----------------------------------------------------------
    def add_task(self, text: str = "", date: int | None = None, focus: bool = True) -> None:
        """Add a task at the top of the list."""
        self.flush_active_input()
        date = store.now_ms() if date is None else date
        task = Task(store.make_task_id(date), text, date, False)
        self.tasks.append(task)
        row = TaskRow(task)
        self.rows[task.id] = row
        container = self.container

        if container.children:
            container.mount(row, before=0)
        else:
            container.mount(row)

        if focus:
            self.focus_row(row)

        self.call_after_refresh(self.update_divider)
        self.update_empty_filter()
        self.update_title()
        self.save_tasks()

    def check_first(self, focus: bool = True) -> None:
        """Always keep at least one task; seed welcome tasks on first run."""

        if not self.tasks:
            if self.first_check:
                now = store.now_ms()
                self.add_task("You can also use the filter", now - 4, focus=False)
                self.add_task("Meant for shortform keywords", now - 3, focus=False)
                self.add_task("Add and remove tasks anytime", now - 2, focus=False)
                self.add_task("Check the buttons above", now - 1, focus=False)
                self.add_task(f"Welcome to {NAME}", now, focus=False)
            else:
                self.add_task(focus=False)

        self.first_check = False

        if focus:
            self.call_after_refresh(self.focus_first)

    # ---- Editing ---------------------------------------------------------
    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        """Debounce saving while typing, like the web version's 400ms input delay."""
        widget = event.text_area

        if not isinstance(widget, TaskInput):
            return

        row = self.rows.get(widget.task_id)

        if row:
            row.refresh_important()

        if self.input_timer is not None:
            self.input_timer.stop()

        self.pending_input = widget
        self.input_timer = self.set_timer(0.4, self.flush_pending)

    def flush_pending(self) -> None:
        widget = self.pending_input
        self.pending_input = None

        if widget is not None:
            self.update_input(widget)

    def on_descendant_blur(self, event: events.DescendantBlur) -> None:
        if isinstance(event.widget, TaskInput):
            self.update_input(event.widget, reflect=True)

    def flush_active_input(self) -> None:
        """Save any pending or focused edit right away."""

        if self.input_timer is not None:
            self.input_timer.stop()
            self.input_timer = None

        if self.pending_input is not None:
            self.update_input(self.pending_input)
            self.pending_input = None

        widget = self.focused_widget() if self.screen_stack else None

        if isinstance(widget, TaskInput):
            self.update_input(widget)

    def update_input(self, widget: TaskInput, reflect: bool = False) -> None:
        """Store an input's trimmed text in its task (reflect also trims the widget)."""
        value = widget.text.strip()

        if reflect and widget.text != value:
            widget.load_text(value)

        task = self.get_task(widget.task_id)

        if task is not None and task.text.strip() != value:
            task.text = value
            task.date = store.now_ms()
            self.update_title()
            row = self.rows.get(task.id)

            if row:
                row.refresh_state()

            self.save_tasks()

    # ---- Row actions -----------------------------------------------------
    def on_task_action(self, message: TaskAction) -> None:
        self.do_task_action(message.task_id, message.kind)

    def on_add_requested(self, message: AddRequested) -> None:
        self.add_task()

    def on_move_requested(self, message: MoveRequested) -> None:
        self.move_input(message.direction)

    def act_on_focused(self, kind: str) -> None:
        row = self.focused_row()

        if row is not None:
            self.do_task_action(row.task_data.id, kind)

    def do_task_action(self, task_id: str, kind: str) -> None:
        task = self.get_task(task_id)

        if task is None:
            return

        if kind == "check":
            self.toggle_check(task)
        elif kind == "bump":
            self.bump_task(task)
        elif kind == "remove":
            self.remove_task(task)

    def toggle_check(self, task: Task) -> None:
        """Toggle done and move the task to the top of its section."""
        row = self.rows.get(task.id)

        if row:
            self.update_input(row.input, reflect=True)

        task.done = not task.done
        task.date = store.now_ms()
        self.move_to_top(task)
        self.group_tasks()
        self.reorder_rows()

        if row:
            row.refresh_state()
            self.focus_row(row)

        self.update_title()
        self.save_tasks()

    def bump_task(self, task: Task) -> None:
        """Refresh a task's date and move it to the top of its section."""
        self.flush_active_input()
        task.date = store.now_ms()
        self.move_to_top(task)
        self.group_tasks()
        self.reorder_rows()
        self.update_infos()
        row = self.rows.get(task.id)

        if row:
            self.focus_row(row)

        self.update_title()
        self.save_tasks()

    def remove_task(self, task: Task) -> None:
        """Remove one task and focus its neighbour."""
        self.flush_active_input()
        self.backup_tasks()
        row = self.rows.pop(task.id, None)
        neighbor = None

        if row is not None:
            visible = self.visible_rows()

            if row in visible:
                i = visible.index(row)
                rest = visible[i + 1:] or visible[:i][-1:]
                neighbor = rest[0] if rest else None

            row.remove()

        self.tasks = [t for t in self.tasks if t.id != task.id]
        self.update_empty_filter()
        self.update_title()
        self.save_tasks()

        if not self.tasks:
            self.check_first()
        elif neighbor is not None:
            self.focus_row(neighbor)
        else:
            self.call_after_refresh(self.focus_first)

        self.call_after_refresh(self.update_divider)

    def move_to_top(self, task: Task) -> None:
        """Move a task to the end of the list, which is the top of the display."""

        if task in self.tasks:
            self.tasks.remove(task)
            self.tasks.append(task)

    def group_tasks(self) -> None:
        """Group by done state, keeping order within groups (stable)."""
        self.tasks.sort(key=lambda t: 0 if t.done else 1)

    def sort_by_content(self) -> None:
        """Sort active tasks A-Z (case insensitive), leaving done tasks alone.

        Empty tasks stay on top so a fresh task isn't buried.
        """

        self.flush_active_input()
        done = [t for t in self.tasks if t.done]
        empty = [t for t in self.tasks if not t.done and not t.text.strip()]
        active = [t for t in self.tasks if t.is_active]
        active.sort(key=lambda t: store.sort_key(t.text), reverse=True)
        self.tasks = done + active + empty
        self.reorder_rows()
        self.save_tasks()

    # ---- Bulk remove & undo ---------------------------------------------
    def backup_tasks(self) -> None:
        """Snapshot tasks for Undo; removals within 1.234s share one snapshot."""

        if not self.backup_locked:
            self.tasks_backup = store.clone_tasks(self.tasks)
            self.backup_locked = True

        if self.backup_timer is not None:
            self.backup_timer.stop()

        self.backup_timer = self.set_timer(1.234, self.unlock_backup)

    def unlock_backup(self) -> None:
        self.backup_locked = False

    def remove_tasks_dialog(self) -> None:
        """Show the bulk remove dialog with live counts."""

        if isinstance(self.screen, ModalScreen):
            return

        self.flush_active_input()
        done = [t for t in self.tasks if t.done]
        active = [t for t in self.tasks if t.is_active]
        empty = [t for t in self.tasks if not t.text.strip()]
        total = len(self.tasks)

        buttons = [
            ("Undo", "undo", True, not self.tasks_backup),
            (f"Done ({len(done)})", "done", False, not done),
            (f"Active ({len(active)})", "active", False, not active),
            (f"Empty ({len(empty)})", "empty", False, not empty),
            (f"All ({total})", "all", False, total == 0),
        ]

        async def on_result(choice: str | None) -> None:
            if choice == "undo":
                await self.undo_remove()
            elif choice == "done":
                await self.do_tasks_remove(done)
            elif choice == "active":
                await self.do_tasks_remove(active)
            elif choice == "empty":
                await self.do_tasks_remove(empty)
            elif choice == "all":
                await self.do_tasks_remove(list(self.tasks))
            else:
                self.focus_first()

        self.push_screen(DialogPopup("Remove Tasks", buttons), on_result)

    async def do_tasks_remove(self, tasks: list[Task]) -> None:
        if not tasks:
            return

        self.backup_tasks()
        ids = {t.id for t in tasks}
        self.tasks = [t for t in self.tasks if t.id not in ids]
        self.save_tasks()
        await self.show_tasks()
        self.update_title()

    async def undo_remove(self) -> None:
        """Put back removed tasks, keeping anything added or edited since."""

        if self.tasks_backup:
            self.tasks = store.restore_removed(self.tasks, self.tasks_backup)
            self.tasks_backup = None
            self.save_tasks()
            await self.show_tasks()
            self.update_title()

    # ---- Info ------------------------------------------------------------
    def show_info(self) -> None:
        """Show the info and shortcuts popup."""

        if isinstance(self.screen, ModalScreen):
            return

        self.flush_active_input()

        lines = [
            f"{NAME} — Simple Offline TODO List",
            "",
            f"• Tasks are saved locally in {self.path}",
            '• End a task with "!" to highlight it as important.',
            "• Sort orders active tasks alphabetically (case insensitive).",
            "",
            "Shortcuts",
            "• Enter / Ctrl+N — Add a new task",
            "• Shift+Enter, Alt+Enter, Ctrl+J — Insert a new line",
            "• ↑ / ↓ or Tab — Move between inputs",
            "• Ctrl+Space — Mark focused task as done / active",
            "• Ctrl+B — Bump focused task to the top",
            "• Ctrl+R — Remove focused task",
            "• Ctrl+G — Remove tasks dialog (bulk / undo)",
            "• Ctrl+O — Sort active tasks",
            "• Ctrl+F — Focus filter",
            "• Escape — Clear filter or close dialogs",
            "• Ctrl+Q — Quit",
        ]

        self.push_screen(AlertPopup("\n".join(lines)), lambda _: self.focus_first())

    # ---- External changes ------------------------------------------------
    async def check_file(self) -> None:
        """Reload when another Hoff instance (or an editor) changed the file.

        Without this, two instances on the same file would keep overwriting
        each other's changes with their own in-memory list.
        """

        stamp = store.file_stamp(self.path)

        # Wait until dialogs are closed, the change stays pending until then
        if stamp == self.file_stamp or isinstance(self.screen, ModalScreen):
            return

        try:
            tasks = store.load_tasks(self.path)
        except store.LoadError as e:
            # Probably mid-edit in an editor: keep the current list for now
            if not self.reload_failed:
                self.notify(str(e), severity="warning", timeout=10)

            self.reload_failed = True
            return

        self.reload_failed = False
        self.file_stamp = stamp
        await self.reload_tasks(tasks)

    async def reload_tasks(self, tasks: list[Task]) -> None:
        """Replace the task list, keeping the focus and any unsaved edit."""
        focused = self.focused_widget()
        filter_had_focus = focused is self.filter_input
        edit: tuple[str, str, tuple[int, int]] | None = None

        if isinstance(focused, TaskInput):
            edit = (focused.task_id, focused.text, focused.cursor_location)

        # The pending edit (if any) is re-applied below from the focused input
        if self.input_timer is not None:
            self.input_timer.stop()
            self.input_timer = None

        self.pending_input = None
        self.tasks = tasks
        await self.show_tasks(focus=False)
        self.update_title()

        def restore_focus() -> None:
            if filter_had_focus:
                self.filter_input.focus()
                return

            if edit is None:
                if focused is not None:
                    self.focus_first()

                return

            task_id, text, cursor = edit
            row = self.rows.get(task_id)

            if row is None:
                self.focus_first()
                return

            # Keep what was being typed, on top of the reloaded text
            if row.input.text != text:
                row.input.load_text(text)
                self.update_input(row.input)

            try:
                row.input.cursor_location = cursor
            except Exception:
                pass

            self.focus_input_now(row.input)

        self.call_after_refresh(restore_focus)

    # ---- Navigation ------------------------------------------------------
    def move_input(self, direction: str) -> None:
        """Move focus between the filter and the visible task inputs."""
        items: list[Widget] = [self.filter_input] + [r.input for r in self.visible_rows()]

        if direction == "up":
            items.reverse()

        focused = self.focused_widget()
        waypoint = False

        for item in items:
            if waypoint:
                item.focus()
                item.scroll_visible()
                return

            if item is focused:
                waypoint = True

        if not waypoint:
            self.focus_first()

    # ---- Filter ----------------------------------------------------------
    def schedule_filter(self) -> None:
        if self.filter_timer is not None:
            self.filter_timer.stop()

        self.filter_timer = self.set_timer(0.12, self.do_filter)

    def do_filter(self) -> None:
        """Show tasks whose text or timestamp contains every filter word."""
        words = self.filter_input.value.strip().lower().split()

        for row in self.rows.values():
            text = row.task_data.text.lower()
            info = row.info_plain().lower()
            row.display = all(w in text or w in info for w in words)

        self.update_empty_filter()
        self.update_divider()

    def clear_filter(self) -> None:
        self.filter_input.value = ""
        self.do_filter()

    def update_empty_filter(self) -> None:
        value = self.filter_input.value.strip()
        empty = self.main.query_one("#empty_filter", Static)
        empty.set_class(bool(value) and not self.visible_rows(), "visible")


def main() -> None:
    parser = argparse.ArgumentParser(prog="hoff", description="Hoff — a minimal TODO and quick-note TUI.")

    parser.add_argument(
        "-f",
        "--file",
        type=Path,
        default=None,
        help="tasks file (default: $HOFF_FILE or $XDG_DATA_HOME/hoff/tasks.json)",
    )

    args = parser.parse_args()
    path = args.file.expanduser() if args.file else store.default_path()

    # Refuse to start on a broken file rather than replace it with a fresh list
    try:
        tasks = store.load_tasks(path)
    except store.LoadError as e:
        sys.exit(f"hoff: {e}\nFix or move the file, then start Hoff again.")

    HoffApp(path, tasks).run()


if __name__ == "__main__":
    main()
