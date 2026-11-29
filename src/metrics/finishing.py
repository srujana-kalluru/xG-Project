"""
Finishing metrics — goals vs xG, Brier score, conversion rate (PRD §7.6, §7.8).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def goals_minus_xg(shots: pd.DataFrame) -> float:
    """Actual eligible goals minus sum of xG for the same population."""
    eligible = shots[shots["record_validity"] == "valid"]
    return float(eligible["is_goal"].sum()) - float(eligible["xg"].sum())


def conversion_rate(shots: pd.DataFrame, include_penalties: bool = True) -> float:
    """Eligible goals / eligible shots.  Caller must specify penalty treatment."""
    subset = shots if include_penalties else shots[~shots["is_penalty"]]
    eligible = subset[subset["record_validity"] == "valid"]
    n = len(eligible)
    return float(eligible["is_goal"].sum()) / n if n > 0 else float("nan")


def brier_score(shots: pd.DataFrame) -> float:
    """
    Mean squared error between xG probability and binary goal outcome.
    Excludes rows with missing xG.  Not a pure calibration metric.
    """
    eligible = shots[shots["xg"].notna() & (shots["record_validity"] == "valid")]
    if eligible.empty:
        return float("nan")
    return float(np.mean((eligible["xg"].values - eligible["is_goal"].astype(float).values) ** 2))


def xg_calibration_buckets(
    shots: pd.DataFrame,
    n_buckets: int = 10,
) -> pd.DataFrame:
    """
    xG calibration by bucket: observed goal rate vs mean predicted xG (PRD §7.8).

    Returns DataFrame with columns:
        bucket, xg_low, xg_high, mean_xG, observed_goal_rate, n_shots.
    """
    eligible = shots[shots["xg"].notna() & (shots["record_validity"] == "valid")].copy()
    if eligible.empty:
        return pd.DataFrame()
    eligible["bucket"] = pd.cut(eligible["xg"], bins=n_buckets, labels=False)
    grouped = eligible.groupby("bucket").agg(
        mean_xG=("xg", "mean"),
        observed_goal_rate=("is_goal", "mean"),
        n_shots=("xg", "count"),
        xg_low=("xg", "min"),
        xg_high=("xg", "max"),
    ).reset_index()
    return grouped


def player_finishing_table(shots: pd.DataFrame, min_shots: int = 10) -> pd.DataFrame:
    """
    Per-player finishing statistics.  Excludes players below min_shots threshold.
    """
    eligible = shots[shots["record_validity"] == "valid"].copy()
    table = (
        eligible.groupby(["shooter_id", "shooter_name"])
        .agg(
            shots=("xg", "count"),
            xG=("xg", "sum"),
            goals=("is_goal", "sum"),
            shots_np=(
                "is_penalty",
                lambda x: (~x).sum(),
            ),
            xG_np=(
                "xg",
                lambda x: x[~shots.loc[x.index, "is_penalty"]].sum(),
            ),
            goals_np=(
                "is_goal",
                lambda x: x[~shots.loc[x.index, "is_penalty"]].sum(),
            ),
        )
        .reset_index()
    )
    table["goals_minus_xG"] = table["goals"] - table["xG"]
    table["conversion_rate"] = table["goals"] / table["shots"].replace(0, float("nan"))
    return table[table["shots"] >= min_shots].sort_values("xG", ascending=False)
