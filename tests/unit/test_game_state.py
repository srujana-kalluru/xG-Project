"""Unit tests for game-state reconstruction (PRD §7.2)."""

import pandas as pd
import pytest
from src.transformations.game_state import (
    _build_cumulative_score,
    compute_game_state_exposure,
    reconstruct_game_states,
)

MANUTD_ID = "manutd"
OPPONENT_ID = "opponent"


def _make_goals(*records) -> pd.DataFrame:
    cols = [
        "canonical_match_id", "scoring_team_id", "credited_to_home",
        "elapsed_seconds", "period", "provider_sequence_id",
        "is_disallowed", "is_shootout", "is_own_goal",
    ]
    return pd.DataFrame(records, columns=cols)


def _make_shots(*records) -> pd.DataFrame:
    cols = [
        "canonical_match_id", "home_team_id", "away_team_id",
        "elapsed_seconds", "period",
    ]
    return pd.DataFrame(records, columns=cols)


class TestReconstructGameStates:
    def test_leading_state_after_first_goal(self):
        goals = _make_goals(
            ("m1", MANUTD_ID, True, 1200.0, 1, 1, False, False, False),
        )
        shots = _make_shots(
            ("m1", MANUTD_ID, OPPONENT_ID, 1800.0, 1),
        )
        result = reconstruct_game_states(shots, goals, MANUTD_ID)
        assert result.iloc[0]["game_state"] == "leading"

    def test_drawing_state_before_any_goal(self):
        goals = _make_goals(
            ("m1", MANUTD_ID, True, 2000.0, 1, 1, False, False, False),
        )
        shots = _make_shots(
            ("m1", MANUTD_ID, OPPONENT_ID, 600.0, 1),
        )
        result = reconstruct_game_states(shots, goals, MANUTD_ID)
        assert result.iloc[0]["game_state"] == "drawing"
        assert result.iloc[0]["manutd_score_before"] == 0

    def test_trailing_after_opponent_goal(self):
        goals = _make_goals(
            ("m1", OPPONENT_ID, False, 300.0, 1, 1, False, False, False),
        )
        shots = _make_shots(
            ("m1", MANUTD_ID, OPPONENT_ID, 1000.0, 1),
        )
        result = reconstruct_game_states(shots, goals, MANUTD_ID)
        assert result.iloc[0]["game_state"] == "trailing"

    def test_disallowed_goal_excluded(self):
        goals = _make_goals(
            ("m1", MANUTD_ID, True, 600.0, 1, 1, True, False, False),
        )
        shots = _make_shots(
            ("m1", MANUTD_ID, OPPONENT_ID, 1200.0, 1),
        )
        result = reconstruct_game_states(shots, goals, MANUTD_ID)
        assert result.iloc[0]["game_state"] == "drawing"

    def test_shootout_goal_excluded(self):
        goals = _make_goals(
            ("m1", MANUTD_ID, True, 5400.0, 2, 1, False, True, False),
        )
        shots = _make_shots(
            ("m1", MANUTD_ID, OPPONENT_ID, 5000.0, 2),
        )
        result = reconstruct_game_states(shots, goals, MANUTD_ID)
        assert result.iloc[0]["game_state"] == "drawing"


class TestExposure:
    def test_full_match_drawing(self):
        timeline = pd.DataFrame([
            {"elapsed_seconds": 0.0, "game_state": "drawing"},
        ])
        exp = compute_game_state_exposure(timeline, total_duration_seconds=5400.0)
        assert abs(exp["drawing"] - 90.0) < 0.01
        assert exp["leading"] == 0.0
        assert exp["trailing"] == 0.0

    def test_mixed_states(self):
        timeline = pd.DataFrame([
            {"elapsed_seconds": 0.0, "game_state": "drawing"},
            {"elapsed_seconds": 1800.0, "game_state": "leading"},
        ])
        exp = compute_game_state_exposure(timeline, total_duration_seconds=5400.0)
        assert abs(exp["drawing"] - 30.0) < 0.01
        assert abs(exp["leading"] - 60.0) < 0.01
