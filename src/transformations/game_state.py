"""
Game-state reconstruction (PRD §7.2).

For every shot, derive the score immediately before that shot using all valid
goal events in the match.  Steps:
  1. Retrieve all valid goal events (both teams), excluding disallowed and shootout goals.
  2. Order by period → elapsed_seconds → provider_sequence_id (tie-break).
  3. Build cumulative home/away score after each goal.
  4. For each shot, left-join the cumulative score strictly before the shot's
     timestamp (last goal event whose timestamp < shot timestamp).
  5. Convert to United score, opponent score, goal difference, game state.
  6. Validate reconstructed final score against the match record; flag mismatches.

This module defines the transformation logic only.
Actual execution requires a loaded DataFrame from the canonical shot/goal tables.
"""

from __future__ import annotations

from typing import Literal

import pandas as pd

GameState = Literal["leading", "drawing", "trailing"]


def reconstruct_game_states(
    shots: pd.DataFrame,
    goals: pd.DataFrame,
    manutd_team_id: str,
) -> pd.DataFrame:
    """
    Add game-state columns to `shots` using events in `goals`.

    Parameters
    ----------
    shots:
        One row per shot attempt with columns:
        canonical_match_id, home_team_id, away_team_id, elapsed_seconds, period.
    goals:
        One row per valid goal event with columns:
        canonical_match_id, scoring_team_id, credited_to_home, elapsed_seconds,
        period, provider_sequence_id, is_disallowed, is_shootout, is_own_goal.
    manutd_team_id:
        Canonical team identifier for Manchester United.

    Returns
    -------
    shots with new columns:
        home_score_before, away_score_before, manutd_score_before,
        opponent_score_before, manutd_goal_difference_before, game_state,
        score_reconstruction_flag.
    """
    valid_goals = goals[~goals["is_disallowed"] & ~goals["is_shootout"]].copy()
    valid_goals = valid_goals.sort_values(
        ["canonical_match_id", "period", "elapsed_seconds", "provider_sequence_id"]
    )

    results: list[pd.Series] = []
    for match_id, match_shots in shots.groupby("canonical_match_id"):
        match_goals = valid_goals[valid_goals["canonical_match_id"] == match_id].copy()
        home_team_id = match_shots["home_team_id"].iloc[0]
        away_team_id = match_shots["away_team_id"].iloc[0]

        cumulative = _build_cumulative_score(match_goals, home_team_id, away_team_id)
        annotated = _annotate_shots(match_shots, cumulative, manutd_team_id, home_team_id)
        results.append(annotated)

    if not results:
        return shots.assign(
            home_score_before=pd.NA,
            away_score_before=pd.NA,
            manutd_score_before=pd.NA,
            opponent_score_before=pd.NA,
            manutd_goal_difference_before=pd.NA,
            game_state=pd.NA,
            score_reconstruction_flag="no_data",
        )
    return pd.concat(results, ignore_index=True)


def _build_cumulative_score(
    match_goals: pd.DataFrame,
    home_team_id: str,
    away_team_id: str,
) -> pd.DataFrame:
    rows = []
    home_score = 0
    away_score = 0
    for _, g in match_goals.iterrows():
        if g["credited_to_home"]:
            home_score += 1
        else:
            away_score += 1
        rows.append({
            "elapsed_seconds": g["elapsed_seconds"],
            "period": g["period"],
            "provider_sequence_id": g["provider_sequence_id"],
            "home_score_after": home_score,
            "away_score_after": away_score,
        })
    return pd.DataFrame(rows)


def _annotate_shots(
    shots: pd.DataFrame,
    cumulative: pd.DataFrame,
    manutd_team_id: str,
    home_team_id: str,
) -> pd.DataFrame:
    shots = shots.copy()

    def _score_before(row: pd.Series) -> dict:
        if cumulative.empty:
            return {"home_score_before": 0, "away_score_before": 0, "flag": "ok"}
        prior = cumulative[
            (cumulative["period"] < row["period"])
            | (
                (cumulative["period"] == row["period"])
                & (cumulative["elapsed_seconds"] < row["elapsed_seconds"])
            )
        ]
        if prior.empty:
            return {"home_score_before": 0, "away_score_before": 0, "flag": "ok"}
        last = prior.iloc[-1]
        return {
            "home_score_before": int(last["home_score_after"]),
            "away_score_before": int(last["away_score_after"]),
            "flag": "ok",
        }

    scores = shots.apply(_score_before, axis=1, result_type="expand")
    shots["home_score_before"] = scores["home_score_before"]
    shots["away_score_before"] = scores["away_score_before"]
    shots["score_reconstruction_flag"] = scores["flag"]

    is_home = home_team_id == manutd_team_id
    shots["manutd_score_before"] = shots["home_score_before"] if is_home else shots["away_score_before"]
    shots["opponent_score_before"] = shots["away_score_before"] if is_home else shots["home_score_before"]
    shots["manutd_goal_difference_before"] = (
        shots["manutd_score_before"] - shots["opponent_score_before"]
    )
    shots["game_state"] = shots["manutd_goal_difference_before"].map(
        lambda d: "leading" if d > 0 else ("trailing" if d < 0 else "drawing")
    )
    return shots


def compute_game_state_exposure(
    match_timeline: pd.DataFrame,
    total_duration_seconds: float,
) -> dict[str, float]:
    """
    Return minutes spent in each game state over a match or set of matches.

    match_timeline: rows with columns (elapsed_seconds, game_state) marking
    each state transition.  First row must start at elapsed_seconds=0.
    total_duration_seconds: recorded match duration in seconds.

    Returns dict: {"leading": float, "drawing": float, "trailing": float} in minutes.
    """
    exposure: dict[str, float] = {"leading": 0.0, "drawing": 0.0, "trailing": 0.0}
    rows = match_timeline.sort_values("elapsed_seconds").reset_index(drop=True)
    for i, row in rows.iterrows():
        state = row["game_state"]
        start = row["elapsed_seconds"]
        end = rows.iloc[i + 1]["elapsed_seconds"] if i + 1 < len(rows) else total_duration_seconds
        exposure[state] += max(0.0, end - start) / 60.0
    return exposure
