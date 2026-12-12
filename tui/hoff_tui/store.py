# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) Hoff contributors. See LICENSE at the repository root.
"""Task storage and time helpers, mirroring the web version's logic.

Tasks are stored as a JSON list using the same shape the web version keeps
in localStorage (`tasks_v2`), so data can be copied between the two:

    [{"id": "...", "text": "...", "date": <ms epoch>, "done": false}, ...]

As in the web version, the list order is the display order reversed:
the last item is shown at the top.
"""

from __future__ import annotations

import json
import math
import os
import random
import re
import string
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

SECOND = 1000
MINUTE = 60 * SECOND
HOUR = 60 * MINUTE
DAY = 24 * HOUR
MONTH = 30 * DAY
YEAR = 365 * DAY


def now_ms() -> int:
    return int(time.time() * 1000)


def random_string(n: int) -> str:
    chars = string.ascii_letters + string.digits
    return "".join(random.choice(chars) for _ in range(n))


def make_task_id(date: int | None = None) -> str:
    """Unique id in the web version's format: <ms>_<5 random chars>."""
    return f"{now_ms() if date is None else date}_{random_string(5)}"


@dataclass
class Task:
    id: str
    text: str
    date: int
    done: bool = False

    def to_dict(self) -> dict:
        return {"id": self.id, "text": self.text, "date": self.date, "done": bool(self.done)}

    @property
    def is_active(self) -> bool:
        return not self.done and bool(self.text.strip())

    @property
    def is_important(self) -> bool:
        return not self.done and self.text.strip().endswith("!")


def clone_tasks(tasks: list[Task]) -> list[Task]:
    return [Task(t.id, t.text, t.date, bool(t.done)) for t in tasks]


def default_path() -> Path:
    """Tasks file location: $HOFF_FILE, else $XDG_DATA_HOME/hoff/tasks.json."""
    env = os.environ.get("HOFF_FILE")

    if env:
        return Path(env).expanduser()

    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return Path(base) / "hoff" / "tasks.json"


def load_tasks(path: Path) -> list[Task]:
    """Load and sanitize tasks, like the web version's load_tasks."""

    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []

    if not isinstance(saved, list):
        return []

    tasks: list[Task] = []
    seen: set[str] = set()

    for item in saved:
        if not isinstance(item, dict):
            continue

        tid = item.get("id")

        if not isinstance(tid, str) or not tid or tid in seen:
            tid = make_task_id()

        seen.add(tid)
        text = item.get("text") if isinstance(item.get("text"), str) else ""
        date = item.get("date")

        if isinstance(date, bool) or not isinstance(date, (int, float)) or not math.isfinite(date):
            date = now_ms()

        tasks.append(Task(tid, text, int(date), bool(item.get("done"))))

    return tasks


def save_tasks(path: Path, tasks: list[Task]) -> None:
    """Atomically write tasks to disk, ignoring errors like the web version."""

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".tasks-", suffix=".json", dir=path.parent)

        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump([t.to_dict() for t in tasks], f, ensure_ascii=False, indent=1)

        os.replace(tmp, path)
    except OSError:
        pass


def round_half_up(n: float, decimals: int) -> float:
    """Round like JavaScript's Math.round (half up), not Python's banker's rounding."""
    factor = 10 ** decimals
    return math.floor(n * factor + 0.5) / factor


def format_number(n: float) -> str:
    """Format like JavaScript numbers: 2.0 -> "2", 1.3 -> "1.3"."""
    return str(int(n)) if n == int(n) else str(n)


def timeago(date: int) -> str:
    """Relative time string, matching the web version (e.g. "1.3 days ago")."""
    diff = max(0, now_ms() - date)

    if diff < MINUTE:
        return "Just Now"

    if diff < HOUR:
        n = round_half_up(diff / MINUTE, 0)
        unit = ("minute", "minutes")

        if n >= 60:
            n, unit = 1, ("hour", "hours")
    elif diff < DAY:
        n = round_half_up(diff / HOUR, 1)
        unit = ("hour", "hours")

        if n >= 24:
            n, unit = 1, ("day", "days")
    elif diff < MONTH:
        n = round_half_up(diff / DAY, 1)
        unit = ("day", "days")

        if n >= 30:
            n, unit = 1, ("month", "months")
    elif diff < YEAR:
        n = round_half_up(diff / MONTH, 1)
        unit = ("month", "months")

        if n >= 12:
            n, unit = 1, ("year", "years")
    else:
        n = round_half_up(diff / YEAR, 1)
        unit = ("year", "years")

    word = unit[0] if n == 1 else unit[1]
    return f"{format_number(n)} {word} ago"


def nice_date(date: int) -> str:
    """Same format as the web's `ddd - dd/mmm/yy - h:MM tt`."""
    d = datetime.fromtimestamp(date / 1000)
    hour = d.hour % 12 or 12
    ampm = "am" if d.hour < 12 else "pm"
    return f"{d:%a - %d/%b/%y} - {hour}:{d:%M} {ampm}"


def info_text(task: Task) -> str:
    """The text shown above a task: its relative time, or "Empty Task"."""
    return timeago(task.date) if task.text else "Empty Task"


def sort_key(text: str) -> list:
    """Case-insensitive natural sort key (like Intl.Collator numeric)."""
    parts = re.split(r"(\d+)", text.strip().casefold())
    return [int(p) if i % 2 else p for i, p in enumerate(parts)]
