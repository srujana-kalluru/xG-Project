"""
Game-state exposure estimation (PRD §7.3).

OpenPlay v0.1.0 provides no match duration field, so exposure is approximated
from the shot/goal timeline within each match:

  State intervals are derived from goal events that change the game state.
  The final state interval runs to a nominal match end of max(elapsed_seconds)
  per match, capped at 95 minutes for regulation time (5700s) and 125 minutes
  for extra-time matches (7500s).

  This produces an approximation, not an exact minute count, because:
  - Stoppage time varies and is not recorded in the data
  - Shots cluster near actions; sparse periods between shots may undercount
    time in a state

  The approximation is sufficient for xG/90 at season or multi-season level.
  Results for individual matches should be treated as indicative only.
"""

from __future__ import annotations

import pandas as pd

REGULATION_SECONDS = 5700   # 90 + 5 min stoppage buffer
EXTRA_TIME_SECONDS = 7500   # 120 + 5 min stoppage buffer


def estimate_exposure(
    shots: pd.DataFrame,
    competition_filter: str | None = None,
    season_filter: str | None = None,
) -> dict[str, float]:
    """
    Estimate minutes spent by Man Utd in each game state across all selected matches.

    Parameters
    ----------
    shots : canonical shots DataFrame with game_state, elapsed_seconds,
            is_goal, is_own_goal, period, source_match_id, competition, season.
    competition_filter, season_filter : optional filters.

    Returns
    -------
    {"leading": float, "drawing": float, "trailing": float}  — minutes.
    """
    subset = shots.copy()
    if competition_filter:
        subset = subset[subset["competition"] == competition_filter]
    if season_filter:
        subset = subset[subset["season"] == season_filter]

    if subset.empty:
        return {"leading": 0.0, "drawing": 0.0, "trailing": 0.0}

    totals: dict[str, float] = {"leading": 0.0, "drawing": 0.0, "trailing": 0.0}

    for match_id, grp in subset.groupby("source_match_id"):
        match_exposure = _exposure_for_match(grp)
        for state, mins in match_exposure.items():
            totals[state] += mins

    return totals


def _exposure_for_match(shots: pd.DataFrame) -> dict[str, float]:
    """
    Estimate game-state exposure for a single match.

    Builds a state timeline from goal events, then sums the duration of each
    state interval.
    """
    # Determine nominal match end
    has_et = shots["period"].fillna(0).astype(int).max() >= 3
    match_end = EXTRA_TIME_SECONDS if has_et else REGULATION_SECONDS

    # Build state transition points from goal events (Man Utd goals change state)
    # We use the already-computed game_state at each shot as a proxy for the
    # current state, rather than re-deriving it from raw goals.
    #
    # Strategy: for each shot with a known game_state, record (elapsed_seconds, game_state).
    # Then compute the duration each state was 'active' between consecutive shots.
    # Gaps between first kick-off and first shot, and last shot to match end, are
    # assigned the state prevailing at that boundary.

    timeline = (
        shots[shots["game_state"].notna() & shots["elapsed_seconds"].notna()]
        [["elapsed_seconds", "game_state"]]
        .sort_values("elapsed_seconds")
        .drop_duplicates("elapsed_seconds")
        .reset_index(drop=True)
    )

    if timeline.empty:
        return {"leading": 0.0, "drawing": 0.0, "trailing": 0.0}

    exposure: dict[str, float] = {"leading": 0.0, "drawing": 0.0, "trailing": 0.0}

    # Interval from kick-off (0s) to first shot
    first_state = timeline["game_state"].iloc[0]
    first_time = float(timeline["elapsed_seconds"].iloc[0])
    exposure[first_state] += first_time / 60.0

    # Intervals between consecutive shots
    for i in range(len(timeline) - 1):
        state = timeline["game_state"].iloc[i]
        duration = float(timeline["elapsed_seconds"].iloc[i + 1]) - float(timeline["elapsed_seconds"].iloc[i])
        exposure[state] += max(0.0, duration) / 60.0

    # Interval from last shot to match end
    last_state = timeline["game_state"].iloc[-1]
    last_time = float(timeline["elapsed_seconds"].iloc[-1])
    remaining = max(0.0, match_end - last_time)
    exposure[last_state] += remaining / 60.0

    return exposure
