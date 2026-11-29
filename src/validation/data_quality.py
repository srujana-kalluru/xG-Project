"""
Data-quality checks for ingested and canonical datasets (PRD §11).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pandas as pd

CheckLevel = Literal["error", "warning", "info"]


@dataclass
class QualityIssue:
    check: str
    level: CheckLevel
    message: str
    affected_rows: int = 0
    details: dict = field(default_factory=dict)


def check_duplicate_ids(df: pd.DataFrame, id_col: str) -> list[QualityIssue]:
    dupes = df[df.duplicated(subset=[id_col], keep=False)]
    if dupes.empty:
        return []
    return [QualityIssue(
        check="duplicate_ids",
        level="error",
        message=f"{len(dupes)} duplicate values in '{id_col}'",
        affected_rows=len(dupes),
        details={"column": id_col, "n_duplicates": len(dupes)},
    )]


def check_missing_xg(df: pd.DataFrame) -> list[QualityIssue]:
    n_missing = df["xg"].isna().sum()
    pct = n_missing / len(df) * 100 if len(df) else 0.0
    issues = []
    if n_missing > 0:
        issues.append(QualityIssue(
            check="missing_xg",
            level="warning",
            message=f"{n_missing} shots ({pct:.1f}%) have NULL xG",
            affected_rows=n_missing,
            details={"n_missing": n_missing, "pct_missing": pct},
        ))
    return issues


def check_xg_range(df: pd.DataFrame) -> list[QualityIssue]:
    out_of_range = df[df["xg"].notna() & ((df["xg"] < 0) | (df["xg"] > 1))]
    issues = []
    if not out_of_range.empty:
        issues.append(QualityIssue(
            check="xg_range",
            level="error",
            message=f"{len(out_of_range)} shots have xG outside [0, 1]",
            affected_rows=len(out_of_range),
        ))
    return issues


def check_outcome_consistency(df: pd.DataFrame) -> list[QualityIssue]:
    """Goal flags must be consistent with canonical_outcome."""
    issues: list[QualityIssue] = []
    if "canonical_outcome" not in df.columns:
        return issues
    mismatch = df[df["is_goal"] & (df["canonical_outcome"] != "goal")]
    if not mismatch.empty:
        issues.append(QualityIssue(
            check="outcome_consistency",
            level="error",
            message=f"{len(mismatch)} shots flagged is_goal but canonical_outcome != 'goal'",
            affected_rows=len(mismatch),
        ))
    return issues


def check_coordinate_bounds(
    df: pd.DataFrame,
    x_col: str = "attacking_x",
    y_col: str = "attacking_y",
    x_max: float = 120.0,
    y_max: float = 80.0,
) -> list[QualityIssue]:
    out = df[
        df[x_col].notna()
        & (
            (df[x_col] < 0) | (df[x_col] > x_max)
            | (df[y_col] < 0) | (df[y_col] > y_max)
        )
    ]
    if out.empty:
        return []
    return [QualityIssue(
        check="coordinate_bounds",
        level="warning",
        message=f"{len(out)} shots have coordinates outside pitch bounds",
        affected_rows=len(out),
        details={"x_max": x_max, "y_max": y_max},
    )]


def run_all_checks(df: pd.DataFrame) -> list[QualityIssue]:
    issues: list[QualityIssue] = []
    if "source_shot_id" in df.columns:
        issues += check_duplicate_ids(df, "source_shot_id")
    if "xg" in df.columns:
        issues += check_missing_xg(df)
        issues += check_xg_range(df)
    issues += check_outcome_consistency(df)
    if "attacking_x" in df.columns:
        issues += check_coordinate_bounds(df)
    return issues


def write_quality_report(issues: list[QualityIssue], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "check": i.check,
            "level": i.level,
            "message": i.message,
            "affected_rows": i.affected_rows,
        }
        for i in issues
    ]
    pd.DataFrame(rows).to_csv(output_path, index=False)
