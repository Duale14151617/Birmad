"""Public-complaint rules and tallies without the database. Counts and outcomes only: nothing here ever handles a name."""
from collections import Counter

CHANNELS = ("in_person", "phone", "letter", "sms", "other")
CATEGORIES = ("conduct", "force", "property", "delay", "corruption", "other")
OUTCOMES = ("substantiated", "not_substantiated", "resolved", "referred", "withdrawn")


def check_new(channel, category):
    if channel not in CHANNELS:
        return "channel", "invalid"
    if category not in CATEGORIES:
        return "category", "invalid"
    return None


def check_close(outcome, received_on, closed_on):
    if outcome not in OUTCOMES:
        return "outcome", "invalid"
    if closed_on < received_on:
        return "closed_on", "before_received"
    return None


def tally(rows):
    """rows: dicts with category, outcome ('' while open), received_on and closed_on (dates or None). Counts by category and by outcome,
    the open total, and the median days to close."""
    by_cat = Counter(r["category"] for r in rows)
    by_out = Counter(r["outcome"] for r in rows if r["outcome"])
    days = sorted((r["closed_on"] - r["received_on"]).days for r in rows if r["closed_on"] and r["received_on"])
    mid = len(days) // 2
    median = None if not days else (days[mid] if len(days) % 2 else (days[mid - 1] + days[mid]) / 2)
    return {"total": len(rows), "open": sum(1 for r in rows if not r["outcome"]),
            "by_category": {k: by_cat.get(k, 0) for k in CATEGORIES}, "by_outcome": {k: by_out.get(k, 0) for k in OUTCOMES},
            "median_days_to_close": median}
