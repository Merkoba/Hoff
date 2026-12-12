# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for the TUI's task storage helpers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hoff_tui import store
from hoff_tui.store import Task


def make(tid: str, text: str = "x", done: bool = False) -> Task:
    return Task(tid, text, 1, done)


def ids(tasks: list[Task]) -> list[str]:
    return [t.id for t in tasks]


def test_load_missing_or_blank_file_is_empty(tmp_path: Path) -> None:
    path = tmp_path / "tasks.json"
    assert store.load_tasks(path) == []
    path.write_text("  \n")
    assert store.load_tasks(path) == []


@pytest.mark.parametrize("content", ["[{\"id\": ", "{\"id\": \"a\"}", "\"text\""])
def test_load_invalid_file_raises(tmp_path: Path, content: str) -> None:
    # Returning [] here would make the app save over the user's real tasks
    path = tmp_path / "tasks.json"
    path.write_text(content)

    with pytest.raises(store.LoadError):
        store.load_tasks(path)


def test_load_sanitizes_items(tmp_path: Path) -> None:
    path = tmp_path / "tasks.json"

    items = [
        {"id": "a", "text": "one", "date": 5, "done": True},
        {"id": "a", "text": 3, "date": True},
        "junk",
    ]

    path.write_text(json.dumps(items))
    tasks = store.load_tasks(path)
    assert len(tasks) == 2
    assert tasks[0] == Task("a", "one", 5, True)
    assert tasks[1].id != "a"
    assert tasks[1].text == ""


def test_save_round_trip_and_no_temp_files(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "tasks.json"
    tasks = [make("a", "one"), make("b", "two", done=True)]
    assert store.save_tasks(path, tasks)
    assert store.load_tasks(path) == tasks
    assert [p.name for p in path.parent.iterdir()] == ["tasks.json"]


def test_save_failure_returns_false(tmp_path: Path) -> None:
    # The parent "directory" is a file, so the write must fail
    blocker = tmp_path / "blocker"
    blocker.write_text("")
    assert not store.save_tasks(blocker / "tasks.json", [make("a")])


def test_file_stamp_changes_on_save(tmp_path: Path) -> None:
    path = tmp_path / "tasks.json"
    assert store.file_stamp(path) is None
    store.save_tasks(path, [make("a")])
    first = store.file_stamp(path)
    store.save_tasks(path, [make("a"), make("b")])
    assert first is not None
    assert store.file_stamp(path) != first


def test_restore_removed_keeps_later_changes() -> None:
    backup = [make("a"), make("b"), make("c")]

    # "b" was removed, then "d" was added and "c" edited
    current = [make("a"), Task("c", "edited", 2), make("d")]

    result = store.restore_removed(current, backup)
    assert ids(result) == ["a", "b", "c", "d"]
    assert result[2].text == "edited"


def test_restore_removed_all_drops_placeholder() -> None:
    backup = [make("a", done=True), make("b"), make("c")]
    current = [make("empty", "")]
    result = store.restore_removed(current, backup)
    assert ids(result) == ["a", "b", "c"]


def test_restore_removed_keeps_done_tasks_first() -> None:
    backup = [make("a", done=True), make("b")]

    # "a" was removed, then "b" was marked done and moved
    current = [make("b", done=True)]

    result = store.restore_removed(current, backup)
    assert all(t.done for t in result)
    assert ids(result) == ["a", "b"]


def test_restore_removed_nothing_missing() -> None:
    current = [make("a"), make("b")]
    assert ids(store.restore_removed(current, [make("a")])) == ["a", "b"]


def test_timeago() -> None:
    now = store.now_ms()
    assert store.timeago(now) == "Just Now"
    assert store.timeago(now - 2 * store.MINUTE) == "2 minutes ago"
    assert store.timeago(now - 36 * store.HOUR) == "1.5 days ago"
