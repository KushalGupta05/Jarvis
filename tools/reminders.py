import re
from datetime import datetime, timedelta

from memory.database import connect


def _parse_when(when):
    raw = str(when).strip().lower()
    now = datetime.now()

    match = re.match(
        r"^(?:in\s+)?(\d+)\s*(minute|minutes|min|mins|hour|hours|hr|hrs|day|days)$", raw
    )
    if match:
        amount = int(match.group(1))
        if amount < 1:
            raise ValueError("Choose a time in the future.")
        unit = match.group(2)
        if unit.startswith(("hour", "hr")):
            return now + timedelta(hours=amount)
        if unit.startswith("day"):
            return now + timedelta(days=amount)
        return now + timedelta(minutes=amount)

    match = re.match(r"^tomorrow\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$", raw)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        meridiem = match.group(3)
        hour = _apply_meridiem(hour, meridiem)
        return (now + timedelta(days=1)).replace(hour=hour, minute=minute, second=0, microsecond=0)

    match = re.match(r"^(?:today\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$", raw)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        meridiem = match.group(3)
        due = now.replace(
            hour=_apply_meridiem(hour, meridiem), minute=minute, second=0, microsecond=0
        )
        if due <= now and raw.startswith("today"):
            raise ValueError("That time has already passed today.")
        if due <= now:
            due += timedelta(days=1)
        return due

    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %I:%M %p", "%Y-%m-%d"):
        try:
            due = datetime.strptime(raw, fmt)
            if fmt == "%Y-%m-%d":
                due = due.replace(hour=9)
            return due
        except ValueError:
            pass

    raise ValueError(
        "Use a time like 'in 10 minutes', '18:30', 'tomorrow 9am', or '2026-06-21 18:30'."
    )


def _apply_meridiem(hour, meridiem):
    if meridiem and not 1 <= hour <= 12:
        raise ValueError("Use an hour from 1 to 12 with am or pm.")
    if meridiem == "pm" and hour < 12:
        return hour + 12
    if meridiem == "am" and hour == 12:
        return 0
    return hour


def set_reminder(text, when):
    if not text.strip():
        raise ValueError("Enter a reminder.")
    due = _parse_when(when)
    if due <= datetime.now():
        raise ValueError("Choose a time in the future.")
    created = datetime.now().isoformat(timespec="seconds")
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO reminders (text, due_at, created_at) VALUES (?, ?, ?)",
            (text, due.isoformat(timespec="seconds"), created),
        )
        reminder_id = cursor.lastrowid
    return f"Reminder #{reminder_id} set for {due.strftime('%Y-%m-%d %H:%M')}: {text}"


def active_reminders():
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, text, due_at FROM reminders WHERE status = 'active' ORDER BY due_at"
        ).fetchall()
    return rows


def list_reminders():
    rows = active_reminders()[:20]
    if not rows:
        return "No active reminders."
    return "\n".join(
        f"#{row['id']} - {datetime.fromisoformat(row['due_at']).strftime('%Y-%m-%d %H:%M')} - {row['text']}"
        for row in rows
    )


def delete_reminder(reminder_id):
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE reminders SET status = 'deleted' WHERE id = ? AND status = 'active'",
            (reminder_id,),
        )
    if cursor.rowcount == 0:
        return f"No active reminder found with id {reminder_id}."
    return f"Deleted reminder #{reminder_id}."


def pop_due_reminders():
    now = datetime.now().isoformat(timespec="seconds")
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        rows = conn.execute(
            "SELECT id, text, due_at FROM reminders WHERE status = 'active' AND due_at <= ? ORDER BY due_at",
            (now,),
        ).fetchall()
        ids = [row["id"] for row in rows]
        if ids:
            placeholders = ",".join("?" for _ in ids)
            conn.execute(
                f"UPDATE reminders SET status = 'done' WHERE id IN ({placeholders})",
                ids,
            )
    return [dict(row) for row in rows]


def add_todo(task):
    if not task.strip():
        raise ValueError("Enter a task.")
    created = datetime.now().isoformat(timespec="seconds")
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO todos (task, created_at) VALUES (?, ?)",
            (task, created),
        )
        todo_id = cursor.lastrowid
    return f"Todo #{todo_id} added: {task}"


def open_todos():
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, task FROM todos WHERE status = 'open' ORDER BY id"
        ).fetchall()
    return rows


def list_todos():
    rows = open_todos()[:50]
    if not rows:
        return "No open todos."
    return "\n".join(f"#{row['id']} - {row['task']}" for row in rows)


def complete_todo(todo_id):
    completed = datetime.now().isoformat(timespec="seconds")
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE todos SET status = 'done', completed_at = ? WHERE id = ? AND status = 'open'",
            (completed, todo_id),
        )
    if cursor.rowcount == 0:
        return f"No open todo found with id {todo_id}."
    return f"Completed todo #{todo_id}."
