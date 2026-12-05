"""Run: python3 backend/apps/callouts/tests/test_complaint_logic.py (pure logic)."""
import importlib.util
import pathlib
from datetime import date

spec = importlib.util.spec_from_file_location("cl", pathlib.Path(__file__).resolve().parents[1] / "complaint_logic.py")
cl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cl)


def test_rules():
    assert cl.check_new("phone", "conduct") is None
    assert cl.check_new("fax", "conduct") == ("channel", "invalid")
    assert cl.check_new("sms", "rude") == ("category", "invalid")
    assert cl.check_close("resolved", date(2026, 12, 1), date(2026, 12, 3)) is None
    assert cl.check_close("resolved", date(2026, 12, 3), date(2026, 12, 1)) == ("closed_on", "before_received")
    assert cl.check_close("maybe", date(2026, 12, 1), date(2026, 12, 3)) == ("outcome", "invalid")


def test_tally():
    rows = [{"category": "conduct", "outcome": "substantiated", "received_on": date(2026, 12, 1), "closed_on": date(2026, 12, 5)},
            {"category": "conduct", "outcome": "resolved", "received_on": date(2026, 12, 1), "closed_on": date(2026, 12, 3)},
            {"category": "force", "outcome": "", "received_on": date(2026, 12, 2), "closed_on": None}]
    t = cl.tally(rows)
    assert (t["total"], t["open"], t["by_category"]["conduct"], t["by_outcome"]["resolved"], t["median_days_to_close"]) == (3, 1, 2, 1, 3.0)
    assert cl.tally([])["median_days_to_close"] is None


if __name__ == "__main__":
    test_rules(); test_tally(); print("complaint logic OK")
