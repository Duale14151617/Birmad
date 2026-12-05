"""Run: python3 backend/apps/callouts/tests/test_logic.py  (pure logic, no Django needed)."""
import importlib.util
import pathlib
from datetime import datetime, timedelta

spec = importlib.util.spec_from_file_location("logic", pathlib.Path(__file__).resolve().parents[1] / "logic.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
T0 = datetime(2026, 12, 5, 8, 0)


def at(mins):
    return T0 + timedelta(minutes=mins)


def test_check_times():
    assert m.check_times({"received_at": at(0)}) is None
    assert m.check_times({"received_at": at(0), "responded_at": at(3), "arrived_at": at(15), "closed_at": at(90)}) is None
    assert m.check_times({"received_at": at(0), "arrived_at": at(5)}) == "arrived_at_needs_responded_at"
    assert m.check_times({"received_at": at(0), "responded_at": at(3), "closed_at": at(9)}) == "closed_at_needs_arrived_at"
    assert m.check_times({"received_at": at(10), "responded_at": at(3)}) == "responded_at_before_previous"
    assert m.check_times({"received_at": at(0), "responded_at": at(5), "arrived_at": at(4)}) == "arrived_at_before_previous"


def test_minutes_median_summary():
    assert m.minutes(at(0), at(7)) == 7 and m.minutes(at(7), at(0)) is None and m.minutes(None, at(1)) is None
    assert m.median([]) is None and m.median([4, None, 2, 10]) == 4 and m.median([1, 2, 3, 4]) == 2.5
    rows = [{"received_at": at(0), "responded_at": at(2), "arrived_at": at(10), "closed_at": at(60)},
            {"received_at": at(0), "responded_at": at(4), "arrived_at": None, "closed_at": None},
            {"received_at": at(0), "responded_at": None, "arrived_at": None, "closed_at": None}]
    s = m.summary(rows)
    assert s == {"total": 3, "open": 2, "median_minutes_to_respond": 3.0, "median_minutes_to_arrive": 10}, s


if __name__ == "__main__":
    test_check_times()
    test_minutes_median_summary()
    print("pass")
