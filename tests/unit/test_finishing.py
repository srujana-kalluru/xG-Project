"""Unit tests for finishing metrics (PRD §7.6, §7.8)."""

import pytest
import pandas as pd
from src.metrics.finishing import (
    brier_score,
    conversion_rate,
    goals_minus_xg,
    xg_calibration_buckets,
)


def _make_shots(records: list[dict]) -> pd.DataFrame:
    defaults = {
        "xg": None,
        "is_goal": False,
        "is_penalty": False,
        "record_validity": "valid",
    }
    rows = [{**defaults, **r} for r in records]
    return pd.DataFrame(rows)


class TestGoalsMinusXG:
    def test_positive_overperformance(self):
        shots = _make_shots([
            {"xg": 0.3, "is_goal": True},
            {"xg": 0.2, "is_goal": True},
        ])
        assert goals_minus_xg(shots) == pytest.approx(1.5, rel=1e-6)

    def test_excludes_invalid(self):
        shots = _make_shots([
            {"xg": 0.5, "is_goal": True, "record_validity": "excluded"},
            {"xg": 0.2, "is_goal": False},
        ])
        assert goals_minus_xg(shots) == pytest.approx(-0.2, rel=1e-6)


class TestConversionRate:
    def test_basic(self):
        shots = _make_shots([
            {"xg": 0.2, "is_goal": True},
            {"xg": 0.1, "is_goal": False},
            {"xg": 0.3, "is_goal": False},
        ])
        assert conversion_rate(shots) == pytest.approx(1 / 3, rel=1e-6)

    def test_empty_returns_nan(self):
        import math
        shots = _make_shots([{"xg": 0.1, "is_goal": False, "is_penalty": False, "record_validity": "excluded"}])
        result = conversion_rate(shots)
        assert math.isnan(result)


class TestBrierScore:
    def test_perfect_prediction(self):
        shots = _make_shots([
            {"xg": 1.0, "is_goal": True},
            {"xg": 0.0, "is_goal": False},
        ])
        assert brier_score(shots) == pytest.approx(0.0, abs=1e-9)

    def test_null_xg_excluded(self):
        shots = _make_shots([
            {"xg": None, "is_goal": True},
            {"xg": 0.5, "is_goal": False},
        ])
        result = brier_score(shots)
        assert result == pytest.approx(0.25, rel=1e-6)
