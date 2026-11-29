"""
Phase 2 ingestion pipeline — OpenPlay → staged → DuckDB.

Filters to Man United shots only across all in-scope competitions and seasons.
Logs provenance and quality issues for every load.

Usage:
    python -m src.ingestion.pipeline [--raw-dir data/raw/openplay] [--team "Man Utd"]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.ingestion import duckdb_loader, provenance
from src.ingestion.coverage_register import COVERAGE_CSV, SEASONS, write_coverage_register
from src.ingestion.download import LICENCE_REF, RAW_DIR, RELEASE_TAG, download_all
from src.staging.openplay import COMP_MAP, stage
from src.validation.data_quality import run_all_checks, write_quality_report

# Competitions in scope (openplay comp codes → canonical names)
IN_SCOPE_COMPS = {
    "eng": "premier_league",
    "ucl": "ucl",
    "uel": "uel",
}

# OpenPlay season codes for 2017/18–2025/26
SEASON_MAP = {
    "1718": "2017/18", "1819": "2018/19", "1920": "2019/20",
    "2021": "2020/21", "2122": "2021/22", "2223": "2022/23",
    "2324": "2023/24", "2425": "2024/25", "2526": "2025/26",
}

MANUTD_TEAM = "Man Utd"


def run(raw_dir: Path = RAW_DIR, team: str = MANUTD_TEAM, skip_download: bool = False) -> None:
    shots_path = raw_dir / "shots.parquet"

    if not shots_path.exists() or not skip_download:
        paths = download_all(dest_dir=raw_dir)
        shots_path = paths["shots.parquet"]
        provenance.record_acquisition(
            source_name="openplay",
            source_url="https://github.com/nlbair/openplay/releases/download/data-v0.1.0/shots.parquet",
            provider_model_version="openplay_xg_v1",
            competition="all",
            season="all",
            original_filename="shots.parquet",
            endpoint=f"github_release/{RELEASE_TAG}",
            extraction_parameters={"release": RELEASE_TAG},
            record_count=None,
            raw_file=shots_path,
            licence_reference=LICENCE_REF,
            extraction_status="ok",
            notes="Full dataset — all competitions and seasons",
        )

    print(f"\nLoading {shots_path} ...")
    raw = pd.read_parquet(shots_path)
    print(f"  {len(raw):,} rows, {raw.shape[1]} columns")

    # Filter to Man United and in-scope competitions/seasons
    mu = raw[
        (raw["team"] == team)
        & (raw["comp"].isin(IN_SCOPE_COMPS))
        & (raw["season"].isin(SEASON_MAP))
    ].copy()
    print(f"  {len(mu):,} Man United shots in scope")

    total_loaded = 0
    coverage_updates: dict[tuple[str, str], dict] = {}

    for op_comp, canonical_comp in IN_SCOPE_COMPS.items():
        for op_season, canonical_season in SEASON_MAP.items():
            subset = mu[(mu["comp"] == op_comp) & (mu["season"] == op_season)]
            if subset.empty:
                continue

            print(f"\n  {canonical_comp} {canonical_season}: {len(subset):,} shots", end="")

            # Stage
            staged = stage(subset, source_file=str(shots_path), extraction_version=RELEASE_TAG)

            # Quality checks
            issues = run_all_checks(staged)
            errors = [i for i in issues if i.level == "error"]
            warnings = [i for i in issues if i.level == "warning"]
            print(f" | {len(errors)} errors, {len(warnings)} warnings", end="")

            # Write quality report
            report_path = Path("reports/data_quality") / f"openplay_{canonical_comp}_{op_season}.csv"
            write_quality_report(issues, report_path)

            # Load to DuckDB
            n = duckdb_loader.upsert_shots(staged, canonical_comp, canonical_season)
            duckdb_loader.log_quality_issues(issues, "openplay", canonical_comp, canonical_season)
            total_loaded += n
            print(f" → {n:,} rows in DB")

            coverage_updates[(canonical_comp, canonical_season)] = {
                "available_matches": subset["match_id"].nunique(),
                "extraction_status": "partial" if errors else "complete",
                "data_quality_status": "flagged" if issues else "ok",
            }

    print(f"\nTotal rows loaded to DuckDB: {total_loaded:,}")
    _update_coverage_register(coverage_updates)
    print(f"Coverage register updated: {COVERAGE_CSV}")


def _update_coverage_register(updates: dict[tuple[str, str], dict]) -> None:
    import csv
    from src.ingestion.coverage_register import COVERAGE_FIELDS

    rows = []
    if COVERAGE_CSV.exists():
        with open(COVERAGE_CSV) as f:
            rows = list(csv.DictReader(f))

    for row in rows:
        key = (row["competition"], row["season"])
        if row["source"] == "openplay" and key in updates:
            upd = updates[key]
            row["available_matches"] = upd["available_matches"]
            row["extraction_status"] = upd["extraction_status"]
            row["data_quality_status"] = upd["data_quality_status"]

    write_coverage_register(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--team", default=MANUTD_TEAM)
    parser.add_argument("--skip-download", action="store_true",
                        help="Use existing raw files; skip download step")
    args = parser.parse_args()
    run(raw_dir=args.raw_dir, team=args.team, skip_download=args.skip_download)
