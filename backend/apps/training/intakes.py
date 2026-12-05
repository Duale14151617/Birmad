"""Training intakes: the pure rules (no database), so they can be tested on their own.

A person's state in an intake is derived, never stored twice: `in_training`, `failed` and `withdrawn` come from the member's status;
`completed` splits into `awaiting_posting` (still in the intake's holding unit) and `posted` (their unit is anywhere else, which is
what a posting is: the existing transfer).
"""
import re

MAX_MEMBERS = 500
NAME_MAX = 150
PHONE_MAX = 24
NUMBER_MAX = 32


def member_state(status, person_unit_id, holding_unit_id):
    if status == "completed":
        return "posted" if person_unit_id != holding_unit_id else "awaiting_posting"
    return status


def clean_rows(rows):
    """Validate the list sent when an intake is registered. Returns (clean_rows, errors); errors are (row_number, field, code).
    Row numbers start at 1. A repeated service number inside the list is an error on the later row."""
    clean, errors, seen = [], [], set()
    if not isinstance(rows, list) or not rows:
        return [], [(0, "members", "members_required")]
    if len(rows) > MAX_MEMBERS:
        return [], [(0, "members", "too_many_members")]
    for i, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            errors.append((i, "row", "invalid_row"))
            continue
        name = " ".join(str(row.get("full_name") or "").split())
        number = str(row.get("service_number") or "").strip()
        phone = str(row.get("phone") or "").strip()
        if not name:
            errors.append((i, "full_name", "name_required"))
        elif len(name) > NAME_MAX:
            errors.append((i, "full_name", "name_too_long"))
        if len(number) > NUMBER_MAX:
            errors.append((i, "service_number", "number_too_long"))
        elif number and number.casefold() in seen:
            errors.append((i, "service_number", "number_repeated"))
        if len(phone) > PHONE_MAX or (phone and not re.fullmatch(r"[+\d][\d \-()]*", phone)):
            errors.append((i, "phone", "phone_invalid"))
        if number:
            seen.add(number.casefold())
        clean.append({"full_name": name, "service_number": number, "phone": phone})
    return clean, errors


def counts(states):
    """{state: n} for a list of derived states, always with every key."""
    keys = ("in_training", "awaiting_posting", "posted", "failed", "withdrawn")
    out = {k: 0 for k in keys}
    for s in states:
        out[s] = out.get(s, 0) + 1
    out["enrolled"] = len(states)
    return out


def intake_status(c):
    """One word for the intake row: in_training while anyone is still training, awaiting_postings while anyone is waiting, else posted."""
    if c["in_training"]:
        return "in_training"
    if c["awaiting_posting"]:
        return "awaiting_postings"
    return "posted"
