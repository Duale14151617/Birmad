"""Run: python3 backend/apps/dashboard/tests/test_readiness_logic.py  (pure logic, no Django needed)."""
import importlib.util
import pathlib
from datetime import date, datetime

spec = importlib.util.spec_from_file_location("readiness_logic", pathlib.Path(__file__).resolve().parents[1] / "readiness_logic.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_current_shift():
    assert m.current_shift(datetime(2026, 12, 5, 9, 0)) == (date(2026, 12, 5), "day")
    assert m.current_shift(datetime(2026, 12, 5, 6, 0)) == (date(2026, 12, 5), "day")
    assert m.current_shift(datetime(2026, 12, 5, 18, 0)) == (date(2026, 12, 5), "night")
    assert m.current_shift(datetime(2026, 12, 5, 23, 59)) == (date(2026, 12, 5), "night")
    assert m.current_shift(datetime(2026, 12, 5, 2, 0)) == (date(2026, 12, 4), "night")  # still last evening's night shift
    assert m.current_shift(datetime(2026, 12, 5, 7, 0), day_start=8) == (date(2026, 12, 4), "night")
    assert m.current_shift(datetime(2026, 3, 1, 1, 0)) == (date(2026, 2, 28), "night")


def test_tally():
    people = [(1, "A"), (2, "A"), (3, "A"), (4, "B"), (5, "B")]
    shift_now = {1: "day", 2: "day", 4: "night", 3: "off"}
    t = m.tally(people, shift_now, standby_ids={3, 5}, armed_ids={1, 3, 4})
    assert t["A"] == {"serving": 3, "on_duty": 2, "armed_on_duty": 1, "unarmed_on_duty": 1, "standby": 1, "not_on_shift": 1, "armed_not_on_duty": 1}, t["A"]
    assert t["B"] == {"serving": 2, "on_duty": 1, "armed_on_duty": 1, "unarmed_on_duty": 0, "standby": 1, "not_on_shift": 1, "armed_not_on_duty": 0}, t["B"]
    # a person is on duty in one shift only: someone rostered 'standby' is not counted on duty
    tot = m.total(t.values())
    assert tot["serving"] == 5 and tot["on_duty"] == 3 and tot["not_on_shift"] == 2 and tot["standby"] == 2 and tot["armed_not_on_duty"] == 1, tot
    assert m.tally([], {}, set(), set()) == {} and m.total([])["serving"] == 0


if __name__ == "__main__":
    test_current_shift()
    test_tally()
    print("pass")
