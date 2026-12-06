"""Weekly command report rules without the database: the week window and the row builders. Counts only: nothing here handles a name."""
from datetime import date, timedelta

KIND_LABELS = {"discharge_operational": "Weapon fired (operation)", "discharge_warning": "Warning shot", "discharge_accidental": "Accidental discharge",
               "force_physical": "Physical force", "force_other": "Other force"}
OUTCOME_LABELS = {"substantiated": "Substantiated", "not_substantiated": "Not substantiated", "resolved": "Resolved", "referred": "Referred", "withdrawn": "Withdrawn"}
CATEGORY_LABELS = {"conduct": "Conduct", "force": "Use of force", "property": "Property", "delay": "Slow response", "corruption": "Corruption", "other": "Other"}


def week_bounds(week_ending):
    """The seven days ending on `week_ending` (inclusive), as (first day, last day)."""
    return week_ending - timedelta(days=6), week_ending


def parse_day(text, today):
    """YYYY-MM-DD, or today when empty. Raises ValueError for anything else or a day in the future."""
    if not text:
        return today
    d = date.fromisoformat(str(text))
    if d > today:
        raise ValueError("The week cannot end in the future.")
    return d


def minutes_text(value):
    return "no data" if value is None else (f"{int(value)} min" if float(value).is_integer() else f"{value:.1f} min")


def count_rows(counts, labels, order=None):
    """[[label, n], ...] for every key in `order` (default: the labels' order), zero included, so a quiet week still shows a full table."""
    keys = order or list(labels)
    rows = [[labels.get(k, k), str(counts.get(k, 0))] for k in keys]
    extra = [[k, str(v)] for k, v in sorted(counts.items()) if k not in keys and v]
    return rows + extra
