import importlib.util
import pathlib
import unittest
from datetime import date

_p = pathlib.Path(__file__).resolve().parents[1] / "command_report_logic.py"
_s = importlib.util.spec_from_file_location("crl", _p)
cl = importlib.util.module_from_spec(_s)
_s.loader.exec_module(cl)


class CommandReportLogicTests(unittest.TestCase):
    def test_week_is_seven_days_inclusive(self):
        a, b = cl.week_bounds(date(2026, 12, 6))
        self.assertEqual((a, b), (date(2026, 11, 30), date(2026, 12, 6)))

    def test_day_parsing(self):
        today = date(2026, 12, 6)
        self.assertEqual(cl.parse_day("", today), today)
        self.assertEqual(cl.parse_day("2026-12-01", today), date(2026, 12, 1))
        with self.assertRaises(ValueError):
            cl.parse_day("2026-12-07", today)
        with self.assertRaises(ValueError):
            cl.parse_day("not a date", today)

    def test_minutes_text(self):
        self.assertEqual(cl.minutes_text(None), "no data")
        self.assertEqual(cl.minutes_text(12.0), "12 min")
        self.assertEqual(cl.minutes_text(12.5), "12.5 min")

    def test_count_rows_keep_zero_rows(self):
        rows = cl.count_rows({"resolved": 2}, cl.OUTCOME_LABELS)
        self.assertEqual(len(rows), len(cl.OUTCOME_LABELS))
        self.assertIn(["Resolved", "2"], rows)
        self.assertIn(["Referred", "0"], rows)


if __name__ == "__main__":
    unittest.main()
