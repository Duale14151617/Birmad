"""Call-out rules without the database: the order of the times and the response figures. Pure, so it can be tested alone."""
from datetime import timedelta

STEPS = ("received_at", "responded_at", "arrived_at", "closed_at")


def check_times(times):
    """times: dict with the four step names (values datetimes or None). Returns an error code or None. Each step needs the one before it,
    and no step may be earlier than the one before it."""
    prev = None
    for name in STEPS:
        value = times.get(name)
        if value is None:
            prev = None if name != "received_at" else prev
            for later in STEPS[STEPS.index(name) + 1:]:
                if times.get(later) is not None:
                    return f"{later}_needs_{name}"
            return None
        if prev is not None and value < prev:
            return f"{name}_before_previous"
        prev = value
    return None


def minutes(a, b):
    """Whole minutes from a to b (rounded down), or None if either is missing or b is earlier."""
    if a is None or b is None or b < a:
        return None
    return int((b - a) / timedelta(minutes=1))


def median(values):
    vals = sorted(v for v in values if v is not None)
    if not vals:
        return None
    mid = len(vals) // 2
    return vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2


def summary(rows):
    """rows: dicts with the four times. Returns counts and the median minutes from receipt to moving and to arrival."""
    to_move = [minutes(r.get("received_at"), r.get("responded_at")) for r in rows]
    to_arrive = [minutes(r.get("received_at"), r.get("arrived_at")) for r in rows]
    return {"total": len(rows), "open": sum(1 for r in rows if r.get("closed_at") is None),
            "median_minutes_to_respond": median(to_move), "median_minutes_to_arrive": median(to_arrive)}
