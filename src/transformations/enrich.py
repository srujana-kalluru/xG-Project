"""
Phase 3 enrichment: reconstruct game states and join match context onto
the canonical shots table.

The OpenPlay v0.1.0 release has no matches file, so:
  - home_team / away_team are derived from the shots data itself (via dim_match)
  - game state is reconstructed from is_goal=True shots in the same dataset
  - manager attribution uses season-level MANAGER_SPELLS (approximate)

Steps
-----
1. Load all Man Utd shots from DuckDB (or accept a DataFrame).
2. Build an in-memory goal log from is_goal=True, record_validity='valid' shots.
3. For each match, walk the goal log chronologically to build cumulative scores.
4. For each shot, look up the score immediately before it (strictly before
   elapsed_seconds, breaking ties by period).
5. Compute manutd_score, opponent_score, goal_difference, game_state.
6. Join home_team / away_team from dim_match.
7. Join manager_name from dim_manager.
8. Upsert enriched shots back to DuckDB.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.canonical.dimensions import MANUTD_TEAM_ID


def enrich_shots(
    shots: pd.DataFrame,
    dim_match: pd.DataFrame,
    dim_manager: pd.DataFrame,
    all_raw_shots: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """
    Enrich canonical shots with game state, home/away teams, manager.

    Parameters
    ----------
    shots : canonical shots DataFrame (Man Utd shots only, from DuckDB)
    dim_match : from dimensions.build_dim_match()
    dim_manager : from dimensions.build_dim_manager()
    all_raw_shots : full raw shots.parquet (all teams) used as the goal log.
        Required for accurate game state; if None, only Man Utd goals are used
        (opponent goals will be missed, biasing game_state toward 'drawing').

    Returns
    -------
    shots with updated columns:
        home_team, away_team,
        home_score_before, away_score_before,
        manutd_score_before, opponent_score_before,
        manutd_goal_difference_before, game_state,
        manager_name, is_split_season_manager
    """
    from src.staging.openplay import COMP_MAP, SEASON_TO_CANONICAL

    shots = shots.copy()

    # 1. Join home_team / away_team and team IDs from dim_match
    shots = shots.merge(
        dim_match[["canonical_match_id", "home_team", "away_team",
                   "home_team_id", "away_team_id"]],
        on="canonical_match_id",
        how="left",
        suffixes=("", "_dm"),
    )
    # Overwrite with values from dim_match (None → dim_match value)
    for col in ["home_team", "away_team", "home_team_id", "away_team_id"]:
        dm_col = f"{col}_dm"
        if dm_col in shots.columns:
            shots[col] = shots[dm_col].combine_first(shots.get(col))
            shots.drop(columns=[dm_col], inplace=True)

    # 2. Build goal log — use all_raw_shots when available for opponent goals
    if all_raw_shots is not None:
        # Build a goal log from the full raw dataset — both teams
        # Map to canonical match_id to join with shots
        raw_goals = all_raw_shots[
            all_raw_shots["is_goal"].astype(bool)
            & ~all_raw_shots["is_disallowed"].astype(bool)
            & ~all_raw_shots["is_shootout"].astype(bool)
            & ~all_raw_shots["is_own_goal"].astype(bool)
        ].copy()
        raw_goals["canonical_match_id"] = (
            raw_goals["comp"].astype(str) + "_"
            + raw_goals["season"].astype(str) + "_"
            + raw_goals["match_id"].astype(str)
        )
        period_map = {
            "FirstHalf": 1, "SecondHalf": 2,
            "ExtraTimeFirstHalf": 3, "ExtraTimeSecondHalf": 4,
        }
        raw_goals = raw_goals.assign(
            period=raw_goals["period"].map(period_map).fillna(0).astype(int),
            elapsed_seconds=raw_goals["minute"] * 60.0 + raw_goals["second"],
            shooting_team_id=raw_goals["team_id"].astype(str),
        )
        goals = raw_goals
    else:
        # Fallback: only Man Utd goals (opponent score will be 0 throughout)
        goals = shots[
            shots["is_goal"].astype(bool)
            & (shots["record_validity"] == "valid")
            & ~shots["is_own_goal"].astype(bool)
        ].copy()

    # 3. Reconstruct cumulative scores per match
    shots = _apply_game_states(shots, goals)

    # 4. Join manager_name — collapse split-season rows to one row per season
    mgr_per_season = (
        dim_manager.groupby("season")
        .agg(
            manager_name=("manager_name", lambda x: " / ".join(sorted(x))),
            is_split_season_manager=("is_split_season", "any"),
        )
        .reset_index()
    )
    # Drop stale columns if they already exist (from prior partial runs)
    shots = shots.drop(columns=["manager_name", "is_split_season_manager"], errors="ignore")
    shots = shots.merge(mgr_per_season, on="season", how="left")

    return shots


def _apply_game_states(shots: pd.DataFrame, goals: pd.DataFrame) -> pd.DataFrame:
    """Add score/game_state columns to shots using the goal log."""
    # Sort goals once globally
    goals = goals.sort_values(
        ["canonical_match_id", "period", "elapsed_seconds"]
    ).copy()

    result_chunks: list[pd.DataFrame] = []

    for match_id, match_shots in shots.groupby("canonical_match_id"):
        match_goals = goals[goals["canonical_match_id"] == match_id]

        # Determine which team is home
        home_team_id_vals = match_shots["home_team_id"].dropna()
        if home_team_id_vals.empty:
            home_team_id = None
        else:
            home_team_id = str(home_team_id_vals.iloc[0])

        chunk = _annotate_match(match_shots, match_goals, home_team_id)
        result_chunks.append(chunk)

    if not result_chunks:
        return shots

    return pd.concat(result_chunks, ignore_index=True)


def _annotate_match(
    shots: pd.DataFrame,
    goals: pd.DataFrame,
    home_team_id: str | None,
) -> pd.DataFrame:
    shots = shots.copy()

    # Build cumulative score timeline: list of (period, elapsed_seconds, home_after, away_after)
    timeline: list[tuple[int, float, int, int]] = []
    h = 0
    a = 0
    for _, g in goals.iterrows():
        # own goals: credit the opposite team
        if g["is_own_goal"]:
            continue  # already filtered in caller, but guard anyway
        shooting_tid = str(int(g["shooting_team_id"])) if pd.notna(g["shooting_team_id"]) else None
        if shooting_tid == home_team_id:
            h += 1
        else:
            a += 1
        p_val = g["period"]
        t_val = g["elapsed_seconds"]
        if pd.isna(p_val) or pd.isna(t_val):
            continue
        timeline.append((int(p_val), float(t_val), h, a))

    def _score_before(row: pd.Series) -> dict:
        p = int(row["period"]) if pd.notna(row["period"]) else 0
        t = float(row["elapsed_seconds"]) if pd.notna(row["elapsed_seconds"]) else 0.0
        h_score, a_score = 0, 0
        for (gp, gt, gh, ga) in timeline:
            if gp < p or (gp == p and gt < t):
                h_score, a_score = gh, ga
            else:
                break
        return {"home_score_before": h_score, "away_score_before": a_score}

    if timeline:
        scores = shots.apply(_score_before, axis=1, result_type="expand")
    else:
        scores = pd.DataFrame(
            {"home_score_before": 0, "away_score_before": 0},
            index=shots.index,
        )

    shots["home_score_before"] = scores["home_score_before"].astype("Int64")
    shots["away_score_before"] = scores["away_score_before"].astype("Int64")

    mu_is_home = home_team_id == MANUTD_TEAM_ID
    shots["manutd_score_before"] = (
        shots["home_score_before"] if mu_is_home else shots["away_score_before"]
    )
    shots["opponent_score_before"] = (
        shots["away_score_before"] if mu_is_home else shots["home_score_before"]
    )
    shots["manutd_goal_difference_before"] = (
        shots["manutd_score_before"] - shots["opponent_score_before"]
    )
    shots["game_state"] = shots["manutd_goal_difference_before"].map(
        lambda d: "leading" if d > 0 else ("trailing" if d < 0 else "drawing")
    )

    return shots
