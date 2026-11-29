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
    "coverage_pct",
    "extraction_status",
    "data_quality_status",
    "gap_reason",
    "notes",
]

ExtractionStatus = Literal["not_started", "complete", "partial", "failed", "not_applicable"]
DataQualityStatus = Literal["ok", "flagged", "unknown"]

# Verified from coverage.csv (OpenPlay v0.1.0, inspected 2026-11-29)
# season keys match OpenPlay format (e.g. '1718'), values: (matches_played, matches_with_events, gaps)
_OPENPLAY_COVERAGE: dict[str, dict[str, tuple[int, int, int]]] = {
    "premier_league": {
        "2017/18": (380, 380, 0),
        "2018/19": (380, 380, 0),
        "2019/20": (380, 379, 1),
        "2020/21": (380, 380, 0),
        "2021/22": (380, 377, 3),
        "2022/23": (380, 380, 0),
        "2023/24": (380, 380, 0),
        "2024/25": (380, 380, 0),
        "2025/26": (380, 380, 0),
    },
    "ucl": {
        "2017/18": (125, 125, 0),
        "2018/19": (125, 125, 0),
        "2019/20": (119, 119, 0),
        "2020/21": (125, 125, 0),
        "2021/22": (125, 125, 0),
        "2022/23": (125, 125, 0),
        "2023/24": (125, 125, 0),
        "2024/25": (189, 189, 0),
        "2025/26": (189, 189, 0),
    },
    "uel": {
        "2017/18": (205, 205, 0),
        "2018/19": (205, 205, 0),
        "2019/20": (197, 197, 0),
        "2020/21": (205, 204, 1),
        "2021/22": (139, 139, 0),
        "2022/23": (141, 141, 0),
        "2023/24": (141, 141, 0),
        "2024/25": (189, 189, 0),
        "2025/26": (189, 189, 0),
    },
}

SEASONS = [
    "2017/18", "2018/19", "2019/20", "2020/21",
    "2021/22", "2022/23", "2023/24", "2024/25", "2025/26",
]

COMPETITIONS = ["premier_league", "ucl", "uel", "fa_cup", "efl_cup"]


def write_coverage_register(rows: list[dict]) -> None:
    COVERAGE_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(COVERAGE_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COVERAGE_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            row.setdefault("missing_matches", "")
            row.setdefault("coverage_pct", "")
            row.setdefault("gap_reason", "")
            row.setdefault("notes", "")
            writer.writerow(row)


def build_register() -> list[dict]:
    """Build coverage register from verified OpenPlay coverage.csv data."""
    rows: list[dict] = []

    for comp in COMPETITIONS:
        for season in SEASONS:
            # OpenPlay
            op_data = _OPENPLAY_COVERAGE.get(comp, {}).get(season)
            if op_data:
                played, with_events, gaps = op_data
                pct = round(100 * with_events / played, 2) if played else 0
                rows.append({
                    "competition": comp,
                    "season": season,
                    "source": "openplay",
                    "expected_matches": played,
                    "available_matches": with_events,
                    "missing_matches": gaps,
                    "coverage_pct": pct,
                    "extraction_status": "not_started",
                    "data_quality_status": "unknown",
                    "gap_reason": "see known_gaps.csv" if gaps else "",
                    "notes": "Verified from coverage.csv v0.1.0",
                })
            elif comp in ("fa_cup", "efl_cup"):
                rows.append({
                    "competition": comp,
                    "season": season,
                    "source": "openplay",
                    "expected_matches": "unknown",
                    "available_matches": "unknown",
                    "missing_matches": "unknown",
                    "coverage_pct": "",
                    "extraction_status": "not_applicable",
                    "data_quality_status": "unknown",
                    "gap_reason": "",
                    "notes": "FA Cup/EFL Cup not in OpenPlay coverage.csv",
                })

            # Understat — PL only, no European/cup
            if comp == "premier_league":
                rows.append({
                    "competition": comp,
                    "season": season,
                    "source": "understat",
                    "expected_matches": 38,
                    "available_matches": "TBD",
                    "missing_matches": "TBD",
                    "coverage_pct": "",
                    "extraction_status": "not_started",
                    "data_quality_status": "unknown",
                    "gap_reason": "",
                    "notes": "Site in maintenance at last check; smoke test pending",
                })
            else:
                rows.append({
                    "competition": comp,
                    "season": season,
                    "source": "understat",
                    "expected_matches": 0,
                    "available_matches": 0,
                    "missing_matches": 0,
                    "coverage_pct": "",
                    "extraction_status": "not_applicable",
                    "data_quality_status": "unknown",
                    "gap_reason": "",
                    "notes": "Understat does not cover this competition",
                })

    return rows


if __name__ == "__main__":
    rows = build_register()
    write_coverage_register(rows)
    print(f"Coverage register written to {COVERAGE_CSV} ({len(rows)} rows)")
