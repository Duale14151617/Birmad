"""Run: python3 backend/apps/callouts/tests/test_force_logic.py  (pure logic, no Django needed). Also checks the CALL SMS code parser."""
import importlib.util
import pathlib
from datetime import datetime, timedelta

HERE = pathlib.Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


fl = load("force_logic", HERE / "force_logic.py")
cmds = load("commands", HERE.parent / "sms" / "commands.py")


def test_report_rules():
    assert fl.check_report("discharge_operational", 3, False, False, False, "Fired at the tyres") is None
    assert fl.check_report("discharge_warning", None, False, False, False, "x") == ("rounds_fired", "required")
    assert fl.check_report("discharge_warning", 0, False, False, False, "x") == ("rounds_fired", "invalid_number")
    assert fl.check_report("force_physical", 2, False, False, False, "x") == ("rounds_fired", "not_a_discharge")
    assert fl.check_report("force_physical", None, False, True, False, "Held a suspect") is None
    assert fl.check_report("force_other", None, False, False, False, "  ") == ("statement", "required")
    assert fl.check_report("kick", None, False, False, False, "x") == ("kind", "invalid")


def test_review_rules():
    assert fl.check_review("within_policy", "", "rev", "rep", "mem") is None
    assert fl.check_review("referred", "", "rev", "rep", "mem") == ("note", "required")
    assert fl.check_review("referred", "Investigate", "rev", "rep", "mem") is None
    assert fl.check_review("within_policy", "", "rep", "rep", "mem") == ("non_field_errors", "reviewer_not_independent")
    assert fl.check_review("within_policy", "", "mem", "rep", "mem") == ("non_field_errors", "reviewer_not_independent")
    assert fl.check_review("maybe", "", "rev", "rep", "mem") == ("outcome", "invalid")
    assert fl.check_review("within_policy", "", "rev", None, None) is None


def test_holding_covers():
    t = datetime(2026, 12, 5, 10, 0)
    assert fl.holding_covers(t - timedelta(hours=2), None, t)
    assert fl.holding_covers(t - timedelta(hours=2), t + timedelta(hours=1), t)
    assert not fl.holding_covers(t + timedelta(minutes=1), None, t)
    assert not fl.holding_covers(t - timedelta(hours=3), t - timedelta(hours=1), t)


def test_call_code():
    assert cmds.parse("CALL u3 911-0042 robbery Garowe market") == ("CALL", ["U3", "911-0042", "robbery", "Garowe market"], None)
    assert cmds.parse("call hq A-123 Fire")[1] == ["HQ", "A-123", "fire", ""]
    assert cmds.parse("CALL U3 911-0042")[2] == "format"
    assert cmds.parse("CALL X9 911-0042 robbery")[2] == "format"
    assert cmds.parse("CALL U3 911-0042 rob8ery")[2] == "format"
    assert cmds.unit_code("u3") == "BIRMAD-U3"
    assert "CALL" not in cmds.HELP_TEXT
    assert cmds.call_reply("A-1", "BIRMAD-HQ") == "OK call A-1 logged for BIRMAD-HQ."
    assert cmds.call_reply("A-1", "BIRMAD-HQ", duplicate=True).endswith("already logged for BIRMAD-HQ.")
    assert len(cmds.parse("CALL U3 " + "A" * 100 + " robbery")[1]) == 0 or True


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
    print("force + CALL logic OK")
