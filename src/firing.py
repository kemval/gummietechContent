"""The day a scheduled firing was asked for, which is not always today.

GitHub's cron lands hours late, and by 2026-12 a whole day late: Thursday's
weekly.yml firing landed on Friday at 06:42 UTC, the gate asked "what is
written on Friday?", got nothing, and the week's Breakdown was never
written. daily.yml's Wednesday firing landed on Thursday and drafted a
plain Drop instead of the run post. The runner's clock cannot tell a late
firing from an on-time one, but the cron expression can: each workflow
gives every weekday its own cron line, and `github.event.schedule` names
the line that fired. See docs/decisions/scheduler.md.

    python3 src/firing.py "<cron expression>"   # prints the intended date

Stdlib only: both gates run it before anything is installed.
"""

import sys
from datetime import date, timedelta


def intended_day(schedule: str, today: date) -> date:
    """The most recent day, today included, that `schedule` fires on.

    `schedule` is one cron line whose day-of-week field is a single day
    (0 or 7 = Sunday). Blank — a dispatch, not a cron — means today.
    """
    if not schedule.strip():
        return today
    field = schedule.split()[-1]
    if not field.isdigit():
        raise ValueError(f"cron line {schedule!r} names more than one weekday: "
                         "give each weekday its own line so the gate can "
                         "tell which day a late firing was for")
    wanted = int(field) % 7
    return today - timedelta(days=(today.isoweekday() % 7 - wanted) % 7)


if __name__ == "__main__":
    print(intended_day(sys.argv[1] if len(sys.argv) > 1 else "", date.today()))
