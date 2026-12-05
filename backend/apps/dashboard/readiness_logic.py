"""Readiness board rules without the database: which shift is running now, and the per-group tally of who is on duty and who is armed.
Pure (no Django), so it can be tested alone.

A night shift that starts the evening of day D runs into the morning of day D+1, so at 02:00 on D+1 the shift in force is D's night."""
from datetime import timedelta

DAY_START_HOUR = 6   # day shift runs from here ...
DAY_END_HOUR = 18    # ... to here; night is the rest


def current_shift(now_local, day_start=DAY_START_HOUR, day_end=DAY_END_HOUR):
    """(duty_date, 'day' | 'night') in force at a local datetime."""
    if day_start <= now_local.hour < day_end:
        return now_local.date(), "day"
    if now_local.hour >= day_end:
        return now_local.date(), "night"
    return now_local.date() - timedelta(days=1), "night"


def tally(people, shift_now, standby_ids, armed_ids):
    """people: list of (person_id, group_key) for everyone serving. shift_now: {person_id: 'day'|'night'|...} for the shift in force.
    standby_ids / armed_ids: sets of person ids. Returns {group_key: counts}. Anyone not on the roster for the shift in force is
    'not_on_shift'. `armed_not_on_duty` is a weapon out while its holder is not on the shift in force: worth a commander's eyes."""
    out = {}
    for pid, group in people:
        c = out.setdefault(group, {"serving": 0, "on_duty": 0, "armed_on_duty": 0, "unarmed_on_duty": 0, "standby": 0,
                                   "not_on_shift": 0, "armed_not_on_duty": 0})
        c["serving"] += 1
        on_duty = shift_now.get(pid) in ("day", "night")
        armed = pid in armed_ids
        if on_duty:
            c["on_duty"] += 1
            c["armed_on_duty" if armed else "unarmed_on_duty"] += 1
        else:
            c["not_on_shift"] += 1
            if armed:
                c["armed_not_on_duty"] += 1
        if pid in standby_ids and not on_duty:
            c["standby"] += 1
    return out


def total(rows):
    keys = ("serving", "on_duty", "armed_on_duty", "unarmed_on_duty", "standby", "not_on_shift", "armed_not_on_duty")
    return {k: sum(r[k] for r in rows) for k in keys}
