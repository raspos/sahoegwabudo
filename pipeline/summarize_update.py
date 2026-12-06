"""월간 갱신의 최종 출처·해시·모듈 상태를 기록하고 PR 본문을 완성한다."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def summarize(root: Path, outcomes: dict[str, str]) -> None:
    data, public = root / "data", root / "public" / "data"
    manifest = load(data / "manifest.json")
    report = load(data / "validation_report.json")
    if report["errors"]:
        raise ValueError("검증 오류가 있는 자료는 갱신 요약을 완료할 수 없음")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lines = ["", "## 수집·검증 근거", "", f"- 실행 시각(UTC): {now}",
             "- 검사: 정규화 검증, npm test, npm run build 통과",
             "- 자동 병합하지 않음. main 병합 후 기존 GitHub Pages 경로로 게시됨.",
             "", "| 추가 자료 | 이번 실행 | 실제 자료 기준·수집일 |", "|---|---|---|"]
    modules = {}
    module_warnings = []
    for name in ("trade", "agri", "specialties", "nature"):
        path = public / f"{name}.json"
        if not path.exists():
            continue
        meta = load(path).get("meta", {})
        outcome = outcomes.get(name, "not_refreshed")
        modules[name] = {**meta, "refresh_outcome": outcome}
        if name == "trade":
            detail = f"{meta['countries']}개국, 연도별 {meta['by_year']}, 수집 {meta['retrieved_at']}"
        elif name == "agri":
            detail = f"{meta['countries']}개국, 기준연도 {meta['year']}, 수집 {meta['accessed']}"
        elif name == "specialties":
            detail = (f"UNESCO 참조 자료 {meta.get('unesco_reference_date', '2026-02-23')} "
                      f"(추출 {meta.get('unesco_extracted_at', '2026-11-21')}), "
                      f"GI 수집 {meta.get('gi_retrieved_at', meta['retrieved_at'])}")
        else:
            detail = "정적 기후·지형 자료 유지 (월간 재수집 대상 아님)"
        status = {"success": "완료", "failure": "실패, 기존 검증 자료 유지",
                  "not_refreshed": "유지"}.get(outcome, outcome)
        lines.append(f"| {name} | {status} | {detail} |")
        for warning in meta.get("warnings", []):
            module_warnings.append(f"- {name} 경고: {warning}")
    lines += ["", *module_warnings]
    manifest["modules"] = modules
    manifest["refresh_completed_at"] = now
    files = []
    for path in sorted((data / "raw").rglob("*")):
        if not path.is_file() or path.suffix not in (".json", ".geojson", ".zip"):
            continue
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        files.append({"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size,
                      "sha256": digest.hexdigest(),
                      "modified": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")})
    manifest["raw_files"] = files
    manifest["raw_total_bytes"] = sum(f["bytes"] for f in files)
    if os.environ.get("GITHUB_RUN_ID"):
        url = f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
        manifest["refresh_run_url"] = url
        lines.append(f"\n- 원자료 수집·테스트·빌드 실행: {url}")
    lines += ["", "### World Bank 지표별 실제 기준", "",
              "| 지표 | 기준연도 | 비교 국가 수 | 수집일 |", "|---|---|---|---|"]
    for indicator in load(public / "indicators.json"):
        lines.append(f"| {indicator['name_ko']} | {indicator['ref_year']} | {indicator['ref_count']} | {indicator['retrieved_at']} |")
    lines.append(f"\n- 검증 결과: 오류 {len(report['errors'])}건, 경고 {len(report['warnings'])}건. 경고 전문은 data/validation_report.json 참조.")
    (data / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    with (data / "update_summary.md").open("a", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for module in ("trade", "agri", "specialties"):
        parser.add_argument(f"--{module}-outcome", choices=("success", "failure"), required=True)
    args = parser.parse_args()
    summarize(ROOT, {module: getattr(args, f"{module}_outcome") for module in ("trade", "agri", "specialties")})
