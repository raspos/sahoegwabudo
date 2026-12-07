"""부분 응답·수집 장애가 한국어 명칭을 퇴행시키지 않는지 검사한다."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build


class CountryLabelTests(unittest.TestCase):
    def countries(self, root, fresh):
        raw, out = root / "raw", root / "out"
        raw.mkdir()
        out.mkdir()
        countries, previous = [], []
        for iso, iso2, m49, capital, currency in [("NOR", "NO", "578", "Oslo", "NOK"), ("GBR", "GB", "826", "London", "GBP")]:
            countries.append({"cca3": iso, "cca2": iso2, "ccn3": m49, "unMember": True,
                              "name": {"common": iso, "official": iso},
                              "translations": {"kor": {"common": iso, "official": iso}},
                              "region": "Europe", "subregion": "Northern Europe", "capital": [capital],
                              "currencies": {currency: {"name": currency}}, "languages": {"eng": "English"}})
            previous.append({"id": iso, "capital_en": [capital], "capital_ko": ["오슬로" if iso == "NOR" else "옛 런던"],
                             "languages_en": ["English"], "languages_ko": ["영어"],
                             "currencies": [{"code": currency, "name_ko": "영국의 경제" if currency == "GBP" else "노르웨이 크로네"}]})
        (raw / "countries.json").write_text(json.dumps(countries), encoding="utf-8")
        (out / "countries.json").write_text(json.dumps(previous), encoding="utf-8")
        if fresh:
            capitals = [{"iso": {"value": "GBR"}, "prop": {"value": "http://www.wikidata.org/prop/direct/P36"},
                         "valLabelEn": {"value": "London"}, "valLabelKo": {"value": "런던"}}]
            codes = [{"kind": {"value": "currency"}, "code": {"value": "GBP"}, "ko": {"value": "영국의 경제"}}]
            for name, bindings in [("wikidata_capital_lang_currency.json", capitals), ("wikidata_codes_ko.json", codes)]:
                (raw / name).write_text(json.dumps({"results": {"bindings": bindings}}), encoding="utf-8")
        with patch.object(build, "RAW", raw), patch.object(build, "OUT", out):
            build.errors.clear()
            build.warnings.clear()
            result = {c["id"]: c for c in build.build_countries()}
            build.errors.clear()
            build.warnings.clear()
        return result

    def test_partial_response_preserves_capital_and_uses_fresh_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.countries(Path(tmp), fresh=True)
            self.assertEqual(result["NOR"]["capital_ko"], ["오슬로"])
            self.assertEqual(result["GBR"]["capital_ko"], ["런던"])
            self.assertEqual(result["GBR"]["currencies"][0]["name_ko"], "파운드 스털링")

    def test_unavailable_source_does_not_restore_wrong_currency(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.countries(Path(tmp), fresh=False)
            self.assertEqual(result["GBR"]["currencies"][0]["name_ko"], "파운드 스털링")


if __name__ == "__main__":
    unittest.main()
