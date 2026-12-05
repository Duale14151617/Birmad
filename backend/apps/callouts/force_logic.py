"""Use-of-force report rules without the database, so they can be tested alone."""

DISCHARGES = ("discharge_operational", "discharge_warning", "discharge_accidental")
KINDS = DISCHARGES + ("force_physical", "force_other")
OUTCOMES = ("within_policy", "referred")


def check_report(kind, rounds, fatality, injury_member, injury_other, statement):
    """Returns (field, code) for the first problem, or None. A discharge needs the number of rounds; rounds make no sense for other force."""
    if kind not in KINDS:
        return "kind", "invalid"
    if not str(statement or "").strip():
        return "statement", "required"
    if kind in DISCHARGES:
        if rounds is None:
            return "rounds_fired", "required"
        if rounds < 1 or rounds > 500:
            return "rounds_fired", "invalid_number"
    elif rounds is not None:
        return "rounds_fired", "not_a_discharge"
    return None


def check_review(outcome, note, reviewer_id, reporter_id, member_user_id):
    """Returns (field, code) or None. The reviewer is neither the person who wrote the report nor the member it is about; a referral needs a note."""
    if outcome not in OUTCOMES:
        return "outcome", "invalid"
    if reviewer_id is not None and reviewer_id in (reporter_id, member_user_id):
        return "non_field_errors", "reviewer_not_independent"
    if outcome == "referred" and not str(note or "").strip():
        return "note", "required"
    return None


def holding_covers(issued_at, returned_at, when):
    """Was the weapon in the member's custody at `when`? (open custody has no return time)"""
    return issued_at <= when and (returned_at is None or when <= returned_at)
