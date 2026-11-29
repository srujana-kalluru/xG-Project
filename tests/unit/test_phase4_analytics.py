"""
Unit tests for Phase 4: exposure estimation and analytical engine.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.analytics.exposure import estimate_exposure, _exposure_for_match
from src.metrics.finishing import goals_minus_xg, brier_score, conversion_rate
from src.metrics.exposure import exposure_adjusted_xg_per_90


# ---------------------------------------------------------------------------
# exposure estimation
# ---------------------------------------------------------------------------

def _shots(rows: list[dict]) -> pd.DataFrame:
    defaults = {
        "game_state": "drawing", "elapsed_seconds": 0.0,
        "period": 1, "source_match_id": "m1",
        "competition": "premier_league", "season": "2022/23",
        "is_goal": False, "xg": 0.1, "is_penalty": False,
        "record_validity": "valid",
    }
    return pd.DataFrame([{**defaults, **r} for r in rows])


def test_exposure_drawing_full_match_no_goals():
    shots = _shots([
        {"elapsed_seconds": 1800.0},  # 30 min
        {"elapsed_seconds": 3600.0},  # 60 min
    ])
    exp = estimate_exposure(shots)
    # Entire match should be drawing; total exposure ≈ 95 min
    total = sum(exp.values())
    assert 90 <= total <= 100
    assert exp["drawing"] > 0
    assert exp["leading"] == 0.0
    assert exp["trailing"] == 0.0


def test_exposure_leading_after_goal():
    shots = _shots([
        {"elapsed_seconds": 1800.0, "game_state": "drawing"},
        {"elapsed_seconds": 3600.0, "game_state": "leading"},
    ])
    exp = estimate_exposure(shots)
    assert exp["leading"] > 0
    assert exp["drawing"] > 0


def test_exposure_all_states_sum_to_match_duration():
    shots = _shots([
        {"elapsed_seconds": 600.0, "game_state": "drawing"},
        {"elapsed_seconds": 2400.0, "game_state": "leading"},
        {"elapsed_seconds": 4200.0, "game_state": "trailing"},
    ])
    exp = _exposure_for_match(shots)
    total = sum(exp.values())
    # Should be close to 95 min (5700s / 60)
    assert abs(total - 95.0) < 1.0


def test_exposure_empty_returns_zeros():
    shots = _shots([])
    exp = estimate_exposure(shots)
    assert exp == {"leading": 0.0, "drawing": 0.0, "trailing": 0.0}


def test_exposure_competition_filter():
    shots = _shots([
        {"competition": "premier_league", "elapsed_seconds": 2700.0, "source_match_id": "m1"},
        {"competition": "ucl", "elapsed_seconds": 2700.0, "source_match_id": "m2"},
    ])
    exp_all = estimate_exposure(shots)
    exp_pl = estimate_exposure(shots, competition_filter="premier_league")
    # Filtering to PL should give roughly half the total (one match of two)
    assert exp_pl["drawing"] < exp_all["drawing"]
    assert exp_pl["drawing"] > 0


# ---------------------------------------------------------------------------
# finishing metrics
# ---------------------------------------------------------------------------

def test_goals_minus_xg_positive():
    shots = _shots([
        {"is_goal": True, "xg": 0.3},
        {"is_goal": True, "xg": 0.3},
        {"is_goal": False, "xg": 0.1},
    ])
    result = goals_minus_xg(shots)
    assert abs(result - (2 - 0.7)) < 0.001


def test_brier_score_perfect_prediction():
    shots = _shots([
        {"is_goal": True, "xg": 1.0},
        {"is_goal": False, "xg": 0.0},
    ])
    assert brier_score(shots) == pytest.approx(0.0)


def test_brier_score_excludes_missing_xg():
    shots = _shots([
        {"is_goal": True, "xg": float("nan")},
        {"is_goal": False, "xg": 0.5},
    ])
    bs = brier_score(shots)
    assert not pd.isna(bs)  # NaN shot excluded, not propagated


def test_conversion_rate_no_penalties():
    shots = _shots([
        {"is_goal": True, "is_penalty": True},   # penalty goal excluded
        {"is_goal": True, "is_penalty": False},
        {"is_goal": False, "is_penalty": False},
    ])
    rate = conversion_rate(shots, include_penalties=False)
    assert rate == pytest.approx(0.5)


# ---------------------------------------------------------------------------
# exposure-adjusted xG/90
# ---------------------------------------------------------------------------

def test_xg_per_90_scales_correctly():
    shots = _shots([
        {"game_state": "drawing", "xg": 0.1},
        {"game_state": "drawing", "xg": 0.1},
    ])
    exposure = {"leading": 0.0, "drawing": 90.0, "trailing": 0.0}
    result = exposure_adjusted_xg_per_90(shots, exposure)
    drawing_row = result[result["game_state"] == "drawing"].iloc[0]
    assert drawing_row["xG_per_90"] == pytest.approx(0.2)


def test_xg_per_90_none_on_low_exposure():
    shots = _shots([{"game_state": "leading", "xg": 0.5}])
    exposure = {"leading": 0.5, "drawing": 90.0, "trailing": 0.0}
    result = exposure_adjusted_xg_per_90(shots, exposure, min_exposure_minutes=1.0)
    leading_row = result[result["game_state"] == "leading"].iloc[0]
    assert leading_row["xG_per_90"] is None or pd.isna(leading_row["xG_per_90"])
