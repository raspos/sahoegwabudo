"""수집 실패를 성공처럼 보이게 기록하지 않는지, 최종 출처 해시가 맞는지 검사한다."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from summarize_update import summarize


class SummaryTests(unittest.TestCase):
    def fixture(self, root, errors=None):
        (root / "data" / "raw" / "fao").mkdir(parents=True)
        public = root / "public" / "data"
        public.mkdir(parents=True)
        (root / "data" / "raw" / "fao" / "qcl.zip").write_bytes(b"source bytes")
        for path, value in {
            "data/manifest.json": {"modules": {"agri": {"year": 2023}}},
            "data/validation_report.json": {"errors": errors or [], "warnings": ["known warning"]},
            "public/data/indicators.json": [{"name_ko": "인구", "ref_year": 2025, "ref_count": 194, "retrieved_at": "2026-12-06"}],
            "public/data/trade.json": {"meta": {"countries": 162, "by_year": {"2024": 142}, "retrieved_at": "2026-11-21"}},
            "public/data/agri.json": {"meta": {"countries": 187, "year": 2024, "accessed": "2026-12-06"}},
        }.items():
            (root / path).write_text(json.dumps(value), encoding="utf-8")
        (root / "data" / "update_summary.md").write_text("기존 변경 요약\n", encoding="utf-8")

    def test_failed_module_keeps_real_date_and_final_manifest(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {}, clear=True):
            root = Path(tmp)
            self.fixture(root)
            summarize(root, {"trade": "failure", "agri": "success"})
            text = (root / "data" / "update_summary.md").read_text(encoding="utf-8")
            self.assertTrue(text.startswith("기존 변경 요약\n"))
            self.assertIn("실패, 기존 검증 자료 유지", text)
            self.assertIn("수집 2026-11-21", text)
            manifest = json.loads((root / "data" / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["modules"]["agri"]["year"], 2024)
            self.assertEqual(manifest["modules"]["trade"]["refresh_outcome"], "failure")
            self.assertEqual(manifest["raw_files"][0]["sha256"], hashlib.sha256(b"source bytes").hexdigest())

    def test_validation_errors_do_not_complete_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root, errors=["invalid country code"])
            before = (root / "data" / "manifest.json").read_bytes()
            with self.assertRaises(ValueError):
                summarize(root, {"trade": "success", "agri": "success"})
            self.assertEqual((root / "data" / "manifest.json").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
