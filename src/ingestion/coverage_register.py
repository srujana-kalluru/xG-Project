"""
Coverage register — tracks expected vs. available match counts
per source × competition × season (PRD §6.3 coverage_register).
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Literal

COVERAGE_CSV = Path("reports/coverage_register.csv")

COVERAGE_FIELDS = [
    "competition",
    "season",
    "source",
    "expected_matches",
    "available_matches",
    "missing_matches",
    "extraction_status",
    "data_quality_status",
    "gap_reason",
    "notes",
]

ExtractionStatus = Literal["not_started", "complete", "partial", "failed", "not_applicable"]
DataQualityStatus = Literal["ok", "flagged", "unknown"]


def write_coverage_register(rows: list[dict]) -> None:
    COVERAGE_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(COVERAGE_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COVERAGE_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            row.setdefault("missing_matches", "")
            row.setdefault("gap_reason", "")
            row.setdefault("notes", "")
            writer.writerow(row)


def build_initial_register() -> list[dict]:
    """Seed the register with expected match counts for PL 2017/18-2025/26."""
    seasons = [
        "2017/18", "2018/19", "2019/20", "2020/21",
        "2021/22", "2022/23", "2023/24", "2024/25", "2025/26",
    ]
    pl_expected = {
        "2017/18": 38, "2018/19": 38, "2019/20": 38, "2020/21": 38,
        "2021/22": 38, "2022/23": 38, "2023/24": 38, "2024/25": 38, "2025/26": 38,
    }
    sources = ["openplay", "understat", "statsbomb_open"]
    rows: list[dict] = []
    for season in seasons:
        for source in sources:
            rows.append({
                "competition": "premier_league",
                "season": season,
                "source": source,
                "expected_matches": pl_expected[season],
                "available_matches": "TBD",
                "missing_matches": "TBD",
                "extraction_status": "not_started",
                "data_quality_status": "unknown",
                "gap_reason": "",
                "notes": "Awaiting Phase 0 source inspection",
            })
    return rows


if __name__ == "__main__":
    rows = build_initial_register()
    write_coverage_register(rows)
    print(f"Coverage register written to {COVERAGE_CSV} ({len(rows)} rows)")
