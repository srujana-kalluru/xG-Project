"""
Phase 4 analytical engine — Man United xG analytics (PRD §7).

Queries the canonical DuckDB shots table and returns structured metric
DataFrames ready for reporting or visualisation.

All public functions accept an optional DuckDB connection so they can be
composed into larger queries without opening a new file connection each time.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from src.ingestion.duckdb_loader import DB_PATH, get_connection
from src.metrics.exposure import exposure_adjusted_xg_per_90
from src.metrics.finishing import (
    brier_score,
    conversion_rate,
    goals_minus_xg,
    player_finishing_table,
    xg_calibration_buckets,
)
from src.analytics.exposure import estimate_exposure


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_shots(
    competition: str | None = None,
    season: str | None = None,
    valid_only: bool = True,
    db_path: Path = DB_PATH,
) -> pd.DataFrame:
    """Load Man Utd shots from DuckDB with optional filters."""
    con = get_connection(db_path)
    clauses = []
    if valid_only:
        clauses.append("record_validity = 'valid'")
    if competition:
        clauses.append(f"competition = '{competition}'")
    if season:
        clauses.append(f"season = '{season}'")
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    df = con.execute(f"SELECT * FROM shots {where}").df()
    con.close()
    return df


# ---------------------------------------------------------------------------
# 1. Season summary
# ---------------------------------------------------------------------------

def season_summary(
    competition: str | None = None,
    db_path: Path = DB_PATH,
) -> pd.DataFrame:
    """
    Per-season xG, goals, shot count, and over/under-performance.

    Returns DataFrame with columns:
        season, competition, manager_name, matches,
        shots, shots_np, xG, xG_np, goals, goals_np,
        goals_minus_xG, goals_minus_xG_np, conversion_rate,
        xG_per_shot, brier_score
    """
    shots = _load_shots(competition=competition, db_path=db_path)
    if shots.empty:
        return pd.DataFrame()

    rows = []
    group_cols = ["competition", "season"]
    for (comp, season), grp in shots.groupby(group_cols):
        np_grp = grp[~grp["is_penalty"].astype(bool)]
        manager = grp["manager_name"].dropna().mode()
        rows.append({
            "season": season,
            "competition": comp,
            "manager_name": manager.iloc[0] if not manager.empty else None,
            "matches": grp["source_match_id"].nunique(),
            "shots": len(grp),
            "shots_np": len(np_grp),
            "xG": round(float(grp["xg"].sum()), 3),
            "xG_np": round(float(np_grp["xg"].sum()), 3),
            "goals": int(grp["is_goal"].sum()),
            "goals_np": int(np_grp["is_goal"].sum()),
            "goals_minus_xG": round(goals_minus_xg(grp), 3),
            "goals_minus_xG_np": round(
                float(np_grp["is_goal"].sum()) - float(np_grp["xg"].sum()), 3
            ),
            "conversion_rate": round(conversion_rate(grp), 4),
            "xG_per_shot": round(
                float(grp["xg"].sum()) / len(grp) if len(grp) > 0 else 0.0, 4
            ),
            "brier_score": round(brier_score(grp), 5),
        })

    return pd.DataFrame(rows).sort_values(["competition", "season"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 2. Game-state breakdown
# ---------------------------------------------------------------------------

def game_state_breakdown(
    competition: str | None = None,
    season: str | None = None,
    db_path: Path = DB_PATH,
) -> pd.DataFrame:
    """
    xG, shots, goals and exposure-adjusted xG/90 by game state.

    Returns DataFrame with columns:
        game_state, shots, xG, goals, exposure_minutes, xG_per_90,
        xG_per_90_np, shots_per_90, goals_per_90
    """
    shots = _load_shots(competition=competition, season=season, db_path=db_path)
    if shots.empty:
        return pd.DataFrame()

    exposure = estimate_exposure(shots)
    return exposure_adjusted_xg_per_90(shots, exposure)


# ---------------------------------------------------------------------------
# 3. Manager comparison
# ---------------------------------------------------------------------------

def manager_comparison(
    competition: str = "premier_league",
    db_path: Path = DB_PATH,
) -> pd.DataFrame:
    """
    Aggregate xG metrics per manager (PL only by default; excludes split seasons).

    Returns DataFrame with columns:
        manager_name, seasons, matches, shots, xG, goals,
        goals_minus_xG, xG_per_shot, conversion_rate,
        xG_per_90_leading, xG_per_90_drawing, xG_per_90_trailing
    """
    shots = _load_shots(competition=competition, db_path=db_path)
    if shots.empty:
        return pd.DataFrame()

    # Exclude split seasons (manager attribution is ambiguous)
    shots = shots[~shots["is_split_season_manager"].fillna(False).astype(bool)]
    if shots.empty:
        return pd.DataFrame()

    rows = []
    for mgr, grp in shots.groupby("manager_name"):
        exposure = estimate_exposure(grp)
        gs_metrics = exposure_adjusted_xg_per_90(grp, exposure).set_index("game_state")

        def _gs_xg90(state: str) -> float | None:
            if state in gs_metrics.index:
                return gs_metrics.loc[state, "xG_per_90"]
            return None

        seasons = grp["season"].nunique()
        rows.append({
            "manager_name": mgr,
            "seasons": seasons,
            "matches": grp["source_match_id"].nunique(),
            "shots": len(grp),
            "xG": round(float(grp["xg"].sum()), 3),
            "goals": int(grp["is_goal"].sum()),
            "goals_minus_xG": round(goals_minus_xg(grp), 3),
            "xG_per_shot": round(float(grp["xg"].sum()) / len(grp), 4),
            "conversion_rate": round(conversion_rate(grp), 4),
            "xG_per_90_leading": _gs_xg90("leading"),
            "xG_per_90_drawing": _gs_xg90("drawing"),
            "xG_per_90_trailing": _gs_xg90("trailing"),
        })

    return pd.DataFrame(rows).sort_values("seasons", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 4. Player xG concentration (HHI)
# ---------------------------------------------------------------------------

def player_concentration(
    competition: str | None = None,
    season: str | None = None,
    min_shots: int = 10,
    db_path: Path = DB_PATH,
) -> dict:
    """
    HHI (Herfindahl-Hirschman Index) for xG concentration across players.

    Returns dict with:
        hhi, top_player, top_player_share, player_table (DataFrame)
    """
    shots = _load_shots(competition=competition, season=season, db_path=db_path)
    if shots.empty:
        return {"hhi": None, "top_player": None, "top_player_share": None, "player_table": pd.DataFrame()}

    total_xg = float(shots["xg"].sum())
    if total_xg == 0:
        return {"hhi": None, "top_player": None, "top_player_share": None, "player_table": pd.DataFrame()}

    per_player = shots.groupby(["shooter_id", "shooter_name"])["xg"].sum().reset_index()
    per_player["xG_share"] = per_player["xg"] / total_xg
    per_player = per_player.sort_values("xg", ascending=False).reset_index(drop=True)

    hhi = float((per_player["xG_share"] ** 2).sum())
    top = per_player.iloc[0]

    table = player_finishing_table(shots, min_shots=min_shots)

    return {
        "hhi": round(hhi, 4),
        "top_player": top["shooter_name"],
        "top_player_share": round(float(top["xG_share"]), 4),
        "player_table": table,
    }


# ---------------------------------------------------------------------------
# 5. xG calibration
# ---------------------------------------------------------------------------

def calibration_report(
    competition: str | None = None,
    n_buckets: int = 10,
    db_path: Path = DB_PATH,
) -> pd.DataFrame:
    """
    xG calibration by probability bucket across all selected seasons.
    """
    shots = _load_shots(competition=competition, db_path=db_path)
    return xg_calibration_buckets(shots, n_buckets=n_buckets)


# ---------------------------------------------------------------------------
# 6. Time-bin xG
# ---------------------------------------------------------------------------

def xg_by_time_bin(
    competition: str | None = None,
    season: str | None = None,
    db_path: Path = DB_PATH,
) -> pd.DataFrame:
    """
    xG, shots, goals aggregated into 15-minute time bins.

    Returns DataFrame with columns:
        bin_label, shots, xG, goals, goals_minus_xG, xG_per_shot
    """
    from src.metrics.definitions import TIME_BINS
    shots = _load_shots(competition=competition, season=season, db_path=db_path)
    if shots.empty:
        return pd.DataFrame()

    rows = []
    for (lo, hi) in TIME_BINS:
        label = f"{lo}–{hi}'" if hi else f"{lo}'+'"
        if hi is None:
            subset = shots[shots["minute"].fillna(0).astype(int) >= lo]
        else:
            subset = shots[
                (shots["minute"].fillna(0).astype(int) >= lo)
                & (shots["minute"].fillna(0).astype(int) <= hi)
            ]
        n = len(subset)
        xg_sum = float(subset["xg"].sum())
        g = int(subset["is_goal"].sum())
        rows.append({
            "bin_label": label,
            "minute_lo": lo,
            "shots": n,
            "xG": round(xg_sum, 3),
            "goals": g,
            "goals_minus_xG": round(g - xg_sum, 3),
            "xG_per_shot": round(xg_sum / n if n > 0 else 0.0, 4),
        })

    return pd.DataFrame(rows)
