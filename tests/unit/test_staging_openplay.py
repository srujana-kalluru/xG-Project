"""Unit tests for OpenPlay staging transformer."""

import pandas as pd
import pytest
from src.staging.openplay import stage


def _raw_shot(**kwargs) -> pd.DataFrame:
    defaults = {
        "comp": "eng", "season": "2324", "match_id": 1, "event_id": 100,
        "event_id_sub": 0, "team_event_id": 1, "period": "FirstHalf",
        "minute": 10, "second": 30, "expanded_minute": 10,
        "team_id": 32, "team": "Man Utd", "is_home": True,
        "opponent_id": 1, "player_id": 99, "player": "Test Player",
        "result": "SavedShot", "is_goal": False, "is_own_goal": False,
        "is_on_target": True, "is_blocked": False, "is_penalty": False,
        "is_shootout": False, "is_big_chance": False, "is_header": False,
        "body_part": "Right Foot", "play_pattern": "Regular Play",
        "shot_zone": "Out Of Box Centre", "shot_target": "Low Centre",
        "is_set_piece": False, "is_fast_break": False, "is_volley": False,
        "is_first_touch": False, "is_one_on_one": False, "is_assisted": True,
        "is_individual_play": False, "is_disallowed": False,
        "x": 72.8, "y": 50.1, "distance_m": 28.5, "visible_angle": 0.25,
        "goal_mouth_y": 49.4, "goal_mouth_z": 0.6,
        "blocked_x": None, "blocked_y": None,
        "xg": 0.05, "assist_player_id": None, "assist_player": None,
        "assist_type": None, "assist_event_type": None, "assist_event_id": None,
        "xg_model": "openplay_xg_v1",
    }
    defaults.update(kwargs)
    return pd.DataFrame([defaults])


class TestStageOpenPlay:
    def test_canonical_outcome_goal(self):
        df = stage(_raw_shot(result="Goal", is_goal=True))
        assert df["canonical_outcome"].iloc[0] == "goal"
        assert df["is_goal"].iloc[0] == True  # noqa: E712

    def test_canonical_outcome_saved(self):
        df = stage(_raw_shot(result="SavedShot"))
        assert df["canonical_outcome"].iloc[0] == "saved"

    def test_canonical_outcome_blocked(self):
        df = stage(_raw_shot(result="BlockedShot", is_blocked=True))
        assert df["canonical_outcome"].iloc[0] == "blocked"

    def test_shootout_excluded(self):
        df = stage(_raw_shot(is_shootout=True))
        assert df["record_validity"].iloc[0] == "excluded"
        assert df["exclusion_reason"].iloc[0] == "shootout"

    def test_disallowed_excluded(self):
        df = stage(_raw_shot(is_disallowed=True))
        assert df["record_validity"].iloc[0] == "excluded"
        assert df["exclusion_reason"].iloc[0] == "disallowed_goal"

    def test_own_goal_flagged(self):
        df = stage(_raw_shot(is_own_goal=True, result="Goal", is_goal=True))
        assert df["record_validity"].iloc[0] == "flagged"

    def test_null_xg_preserved(self):
        df = stage(_raw_shot(xg=None))
        assert pd.isna(df["xg"].iloc[0])

    def test_coordinate_system_label(self):
        df = stage(_raw_shot())
        assert df["coordinate_system"].iloc[0] == "openplay_0_100"

    def test_attacking_x_equals_raw_x(self):
        df = stage(_raw_shot(x=72.8, y=50.1))
        assert float(df["attacking_x"].iloc[0]) == pytest.approx(72.8)
        assert float(df["attacking_y"].iloc[0]) == pytest.approx(50.1)

    def test_period_mapping(self):
        df = stage(_raw_shot(period="SecondHalf"))
        assert int(df["period"].iloc[0]) == 2

    def test_source_name(self):
        df = stage(_raw_shot())
        assert df["source_name"].iloc[0] == "openplay"
