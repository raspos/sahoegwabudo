"""해가 바뀌어도 수집 상한이 과거 연도에 고정되지 않는지 검사한다."""
import runpy
import time
import unittest
from pathlib import Path
from unittest.mock import patch


class SourceYearTests(unittest.TestCase):
    def test_completed_year_advances_and_trade_keeps_old_fallback(self):
        future = time.struct_time((2028, 1, 5, 3, 0, 0, 2, 5, 0))
        pipeline = Path(__file__).resolve().parent
        with patch("time.gmtime", return_value=future):
            fetch = runpy.run_path(str(pipeline / "fetch.py"))
            trade = runpy.run_path(str(pipeline / "trade.py"))
        self.assertEqual(fetch["WB_YEARS"], "1990:2027")
        self.assertEqual(trade["YEARS"][0], 2027)
        self.assertIn(2025, trade["YEARS"])
        self.assertEqual(trade["YEARS"][-1], 2022)
        self.assertNotIn(2028, trade["YEARS"])


if __name__ == "__main__":
    unittest.main()
