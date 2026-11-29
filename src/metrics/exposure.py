"""
Exposure-adjusted xG rate computation (PRD §7.3).

Exposure-adjusted xG/90 = xG generated in a state ÷ minutes spent in that state × 90.
"""

from __future__ import annotations

import pandas as pd


def exposure_adjusted_xg_per_90(
    shots: pd.DataFrame,
    exposure_minutes: dict[str, float],
    min_exposure_minutes: float = 1.0,
) -> pd.DataFrame:
    """
    Compute xG/90 by game state with exposure weighting.

    Parameters
    ----------
    shots:
        Canonical shot table with columns (xg, game_state, is_goal, is_penalty).
        xg must be NULL/NaN when missing — never zero-filled.
    exposure_minutes:
        {"leading": float, "drawing": float, "trailing": float}
    min_exposure_minutes:
        States with less than this many minutes are reported as NaN (insufficient exposure).

    Returns
    -------
    DataFrame with one row per game state and columns:
        game_state, shots, xG, goals, goals_np, xG_np,
        exposure_minutes, xG_per_90, xG_per_90_np, shots_per_90, goals_per_90.
    """
    rows = []
    for state in ("leading", "drawing", "trailing"):
        subset = shots[shots["game_state"] == state]
        exp_min = exposure_minutes.get(state, 0.0)
        xg_total = subset["xg"].sum()
        xg_np = subset.loc[~subset["is_penalty"], "xg"].sum()
        goals = int(subset["is_goal"].sum())
        goals_np = int(subset.loc[~subset["is_penalty"], "is_goal"].sum())
        n_shots = len(subset)

        def _rate(x: float) -> float | None:
            if exp_min < min_exposure_minutes:
                return None
            return x / exp_min * 90

        rows.append({
            "game_state": state,
            "shots": n_shots,
            "xG": xg_total,
            "goals": goals,
            "goals_np": goals_np,
            "xG_np": xg_np,
            "exposure_minutes": exp_min,
            "xG_per_90": _rate(xg_total),
            "xG_per_90_np": _rate(xg_np),
            "shots_per_90": _rate(n_shots),
            "goals_per_90": _rate(goals),
        })
    return pd.DataFrame(rows)
