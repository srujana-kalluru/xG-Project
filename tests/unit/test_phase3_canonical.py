"""
Unit tests for Phase 3: dimension builders and game state enrichment.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.canonical.dimensions import (
    MANAGER_SPELLS,
    SPLIT_SEASONS,
    build_dim_manager,
    build_dim_match,
    build_dim_player,
)
from src.transformations.enrich import _annotate_match


# ---------------------------------------------------------------------------
# dim_manager
# ---------------------------------------------------------------------------

def test_dim_manager_covers_all_seasons():
    df = build_dim_manager()
    seasons = df["season"].unique()
    assert "2017/18" in seasons
    assert "2022/23" in seasons
    assert "2025/26" in seasons


def test_dim_manager_split_season_flag():
    df = build_dim_manager()
    split = df[df["season"].isin(SPLIT_SEASONS)]
    assert split["is_split_season"].all()


def test_dim_manager_no_duplicate_season_manager():
    df = build_dim_manager()
    dupes = df.duplicated(["season", "manager_name"]).sum()
    assert dupes == 0


# ---------------------------------------------------------------------------
# dim_match
# ---------------------------------------------------------------------------

def _make_raw_shots():
    """Minimal synthetic raw shots for 2 matches."""
    return pd.DataFrame([
        # match 1: Man Utd (32) home vs Arsenal (3)
        {"match_id": 100, "comp": "eng", "season": "1718", "team_id": 32, "team": "Man Utd",
         "is_home": True, "opponent_id": 3},
        {"match_id": 100, "comp": "eng", "season": "1718", "team_id": 3, "team": "Arsenal",
         "is_home": False, "opponent_id": 32},
        # match 2: Chelsea (8) home vs Man Utd (32)
        {"match_id": 200, "comp": "eng", "season": "1718", "team_id": 8, "team": "Chelsea",
         "is_home": True, "opponent_id": 32},
        {"match_id": 200, "comp": "eng", "season": "1718", "team_id": 32, "team": "Man Utd",
         "is_home": False, "opponent_id": 8},
    ])


def test_dim_match_home_away_assignment():
    raw = _make_raw_shots()
    df = build_dim_match(raw)
    m1 = df[df["source_match_id"] == "100"].iloc[0]
    assert m1["home_team_id"] == "32"
    assert m1["home_team"] == "Man Utd"
    assert m1["away_team_id"] == "3"
    assert m1["away_team"] == "Arsenal"


def test_dim_match_canonical_match_id_format():
    raw = _make_raw_shots()
    df = build_dim_match(raw)
    assert all(df["canonical_match_id"].str.startswith("eng_"))


def test_dim_match_competition_mapping():
    raw = _make_raw_shots()
    df = build_dim_match(raw)
    assert all(df["competition"] == "premier_league")


def test_dim_player_distinct():
    raw = _make_raw_shots()
    # Add player columns required by build_dim_player
    raw["player_id"] = [10, 11, 12, 13]
    raw["player"] = ["A", "B", "C", "D"]
    df = build_dim_player(raw)
    assert df["player_id"].nunique() == len(df)


# ---------------------------------------------------------------------------
# _annotate_match (game state reconstruction)
# ---------------------------------------------------------------------------

def _make_shots_df(rows):
    return pd.DataFrame(rows, columns=[
        "source_shot_id", "canonical_match_id", "shooting_team_id",
        "home_team_id", "period", "elapsed_seconds", "is_goal",
    ])


def test_game_state_drawing_at_start():
    shots = _make_shots_df([
        ("s1", "m1", "32", "32", 1, 60.0, False),
    ])
    goals = pd.DataFrame(columns=[
        "canonical_match_id", "shooting_team_id", "is_own_goal",
        "period", "elapsed_seconds",
    ])
    result = _annotate_match(shots, goals, home_team_id="32")
    assert result["game_state"].iloc[0] == "drawing"
    assert result["home_score_before"].iloc[0] == 0
    assert result["away_score_before"].iloc[0] == 0


def test_game_state_leading_after_goal():
    shots = _make_shots_df([
        # shot 2 minutes after Man Utd scored
        ("s2", "m1", "32", "32", 1, 180.0, False),
    ])
    goals = pd.DataFrame([{
        "canonical_match_id": "m1", "shooting_team_id": "32",
        "is_own_goal": False, "period": 1, "elapsed_seconds": 60.0,
    }])
    result = _annotate_match(shots, goals, home_team_id="32")
    assert result["game_state"].iloc[0] == "leading"
    assert result["manutd_score_before"].iloc[0] == 1


def test_game_state_trailing():
    shots = _make_shots_df([
        ("s3", "m1", "32", "99", 1, 180.0, False),
    ])
    # Opponent (team 99 is home, Man Utd is away with id "32")
    goals = pd.DataFrame([{
        "canonical_match_id": "m1", "shooting_team_id": "99",
        "is_own_goal": False, "period": 1, "elapsed_seconds": 60.0,
    }])
    result = _annotate_match(shots, goals, home_team_id="99")
    assert result["game_state"].iloc[0] == "trailing"
    assert result["opponent_score_before"].iloc[0] == 1


def test_score_before_uses_strict_less_than():
    """Shot taken at exactly the same time as a goal should not count that goal."""
    shots = _make_shots_df([
        ("s4", "m1", "32", "32", 1, 120.0, False),
    ])
    goals = pd.DataFrame([{
        "canonical_match_id": "m1", "shooting_team_id": "32",
        "is_own_goal": False, "period": 1, "elapsed_seconds": 120.0,
    }])
    result = _annotate_match(shots, goals, home_team_id="32")
    # goal at exactly 120s should NOT be counted before the shot at 120s
    assert result["home_score_before"].iloc[0] == 0
    assert result["game_state"].iloc[0] == "drawing"
