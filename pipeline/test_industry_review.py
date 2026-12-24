"""The reviewed WDI observations do not extend the normal validation interval."""
import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
import fetch


CODE = "NV.IND.TOTL.ZS"
APPROVED = {"1997": 115.483988395994, "2000": 105.209209882196, "2003": 101.92485538698}


def row(year, value, iso="IRQ", code=CODE):
    return {"indicator": {"id": code}, "countryiso3code": iso, "country": {"id": "IQ"},
            "date": year, "value": value}


class IndustryReview(unittest.TestCase):
    def check_rows(self, rows, source="2", code=CODE, iid="industry_va"):
        indicator = {"source_code": code, "indicator_id": iid, "sort": "desc"}
        raw = {"meta": {"id": code, "source": {"id": source}, "name": "industry"},
               "data": rows, "retrieved_at": "2026-12-24"}
        with tempfile.TemporaryDirectory() as tmp, patch.object(build, "RAW", Path(tmp)), \
                patch.object(build, "MIN_RANK_COVERAGE", 1), patch.object(build, "INDICATORS", [indicator]), \
                patch.object(build, "errors", []), patch.object(build, "warnings", []), redirect_stdout(io.StringIO()):
            folder = Path(tmp) / "wb"
            folder.mkdir()
            (folder / (code + ".json")).write_text(json.dumps(raw), encoding="utf-8")
            _, obs = build.build_stats({"IRQ", "KOR"})
            return build.errors, build.warnings, obs

    def test_exact_rows_warn_and_preserve_published_values_and_first_year(self):
        errors, warnings, obs = self.check_rows([row(y, v) for y, v in APPROVED.items()])
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 3)
        for year, value in APPROVED.items():
            self.assertTrue(any(f"IRQ {year}" in msg and str(value) in msg for msg in warnings))
        self.assertEqual(obs["industry_va"]["IRQ"], [[2000, APPROVED["2000"]], [2003, APPROVED["2003"]]])
        self.assertEqual(build.SANITY["industry_va"], (0, 95))

    def test_only_the_identical_series_country_date_and_value_may_warn(self):
        for year, value in APPROVED.items():
            for item, options in (
                (row(year, math.nextafter(value, math.inf)), {}),
                (row(year, 96), {}),
                (row("2004", value), {}),
                (row(year, value, iso="KOR"), {}),
                (row(year, value, code="other"), {}),
                (row(year, value), {"source": "57"}),
                (row(year, value), {"code": "other"}),
                (row(year, value), {"iid": "services_va"}),
            ):
                with self.subTest(item=item, options=options):
                    errors, warnings, _ = self.check_rows([item], **options)
                    self.assertTrue(any("허용 범위 밖" in e for e in errors))
                    self.assertFalse(warnings)

    def test_duplicate_reviewed_rows_still_fail_and_normal_range_passes(self):
        record = row("2000", APPROVED["2000"])
        errors, _, _ = self.check_rows([record, record])
        self.assertTrue(any("중복" in e for e in errors))
        self.assertEqual(self.check_rows([row("2000", 95)])[:2], ([], []))

    def test_reject_different_data_source_before_saving(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(fetch, "RAW", Path(tmp)), \
                patch.object(fetch, "INDICATORS", [{"source_code": CODE}]), \
                patch.object(fetch, "get", return_value=b'[{"sourceid":"57"},[{}]]') as get:
            with self.assertRaisesRegex(RuntimeError, "unexpected WDI source"):
                fetch.fetch_wb()
            self.assertIn("&source=2", get.call_args.args[0])
            self.assertFalse((Path(tmp) / "wb" / (CODE + ".json")).exists())


if __name__ == "__main__":
    unittest.main()
