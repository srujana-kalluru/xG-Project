"""
Stage raw OpenPlay shots.parquet to the canonical shot schema (PRD §6.2).

Field mapping verified against DATA_DICTIONARY.md and shots.parquet schema
inspected on 2026-11-29 (v0.1.0 release, 669,404 rows, 52 columns).

Coordinate system: 0–100 × 0–100, x=100 attacking end. Already normalised —
no direction flip needed; attacking_x == raw_x, attacking_y == raw_y.

xG is NULL for own goals and shots from the team's own half — correct per PRD §7.1.
"""

from __future__ import annotations

import pandas as pd

COMP_MAP = {
    "eng": "premier_league",
    "ucl": "ucl",
    "uel": "uel",
    "uecl": "uecl",
}

OUTCOME_MAP = {
    "Goal": "goal",
    "SavedShot": "saved",
    "BlockedShot": "blocked",
    "MissedShots": "off_target",
    "ShotOnPost": "woodwork",
    "OwnGoal": "goal",
}

SEASON_TO_CANONICAL = {
    "1415": "2014/15", "1516": "2015/16", "1617": "2016/17",
    "1718": "2017/18", "1819": "2018/19", "1920": "2019/20",
    "2021": "2020/21", "2122": "2021/22", "2223": "2022/23",
    "2324": "2023/24", "2425": "2024/25", "2526": "2025/26",
}

def _season_to_canonical(s: str) -> str:
    return SEASON_TO_CANONICAL.get(s, s)


PERIOD_MAP = {
    "FirstHalf": 1,
    "SecondHalf": 2,
    "ExtraTimeFirstHalf": 3,
    "ExtraTimeSecondHalf": 4,
    "PenaltyShootout": 5,
}


def stage(raw: pd.DataFrame, source_file: str = "", extraction_version: str = "v0.1.0") -> pd.DataFrame:
    """
    Map a raw OpenPlay shots DataFrame to the canonical schema.

    Parameters
    ----------
    raw : pd.DataFrame
        As loaded from shots.parquet (all competitions or pre-filtered).
    source_file : str
        Original filename for provenance.
    extraction_version : str
        OpenPlay release tag.

    Returns
    -------
    pd.DataFrame with canonical column names.
    """
    df = raw.copy()

    out = pd.DataFrame()

    # Identity
    out["source_name"]      = pd.Series("openplay", index=df.index)
    out["source_model"]     = df["xg_model"]
    out["source_match_id"]  = df["match_id"].astype(str)
    out["source_event_id"]  = df["event_id"].astype(str)
    out["source_shot_id"]   = df["event_id"].astype(str) + "_" + df["event_id_sub"].astype(str)
    out["canonical_match_id"] = df["comp"].astype(str) + "_" + df["season"].astype(str) + "_" + df["match_id"].astype(str)

    # Match context
    out["match_date"]   = pd.NaT            # not in shots.parquet; join from matches table
    out["season"]       = df["season"].astype(str).map(_season_to_canonical).fillna(df["season"].astype(str))
    out["competition"]  = df["comp"].map(COMP_MAP).fillna(df["comp"])
    out["home_team"]    = None              # not in shots.parquet; join from matches table
    out["away_team"]    = None
    out["venue"]        = None
    out["home_away"]    = df["is_home"].map({True: "home", False: "away"})
    out["opponent"]     = df["opponent_id"].astype(str)   # name requires join

    # Team / player
    out["shooting_team_id"]   = df["team_id"].astype(str)
    out["shooting_team_name"] = df["team"]
    out["shooter_id"]         = df["player_id"].astype(str)
    out["shooter_name"]       = df["player"]
    out["assister_id"]        = df["assist_player_id"].astype(str).where(df["assist_player_id"].notna())
    out["assister_name"]      = df["assist_player"]
    out["player_position"]    = None        # available via qualifier PlayerPosition; not denormalised in shots

    # Time
    out["period"]          = df["period"].map(PERIOD_MAP).astype("Int64")
    out["minute"]          = df["minute"].astype("Int64")
    out["second"]          = df["second"].astype("Int64")
    out["elapsed_seconds"] = df["minute"] * 60.0 + df["second"]
    out["stoppage_time_flag"] = None
    out["extra_time_flag"] = df["period"].isin({"ExtraTimeFirstHalf", "ExtraTimeSecondHalf"})

    # Score / game state — reconstructed separately via game_state.py
    out["home_score_before"]           = pd.NA
    out["away_score_before"]           = pd.NA
    out["manutd_score_before"]         = pd.NA
    out["opponent_score_before"]       = pd.NA
    out["manutd_goal_difference_before"] = pd.NA
    out["game_state"]                  = None

    # Shot / xG
    out["xg"]               = df["xg"].astype("Float64")
    out["provider_outcome"] = df["result"]
    out["canonical_outcome"] = df["result"].map(OUTCOME_MAP).fillna("other")
    out["is_goal"]          = df["is_goal"].astype(bool)
    out["is_penalty"]       = df["is_penalty"].astype(bool)
    out["is_shootout"]      = df["is_shootout"].astype(bool)
    out["is_own_goal"]      = df["is_own_goal"].astype(bool)
    out["is_disallowed"]    = df["is_disallowed"].astype(bool)

    # Spatial — coordinate system already normalised (x=100 attacking)
    out["raw_x"]             = df["x"].astype("Float64")
    out["raw_y"]             = df["y"].astype("Float64")
    out["attacking_x"]       = df["x"].astype("Float64")
    out["attacking_y"]       = df["y"].astype("Float64")
    out["coordinate_system"] = "openplay_0_100"
    out["distance"]          = df["distance_m"].astype("Float64")
    out["angle"]             = df["visible_angle"].astype("Float64")
    out["derived_zone"]      = df["shot_zone"]

    # Shot detail
    out["body_part"]          = df["body_part"]
    out["situation"]          = df["play_pattern"]
    out["assist_type"]        = df["assist_type"]
    out["assist_event_type"]  = df["assist_event_type"]
    out["first_time"]         = df["is_first_touch"]
    out["is_header"]          = df["is_header"].astype(bool)
    out["is_set_piece"]       = df["is_set_piece"].astype(bool)
    out["is_fast_break"]      = df["is_fast_break"].astype(bool)
    out["is_volley"]          = df["is_volley"].astype(bool)
    out["is_one_on_one"]      = df["is_one_on_one"].astype(bool)
    out["is_big_chance"]      = df["is_big_chance"].astype(bool)
    out["is_assisted"]        = df["is_assisted"].astype(bool)
    out["is_individual_play"] = df["is_individual_play"].astype(bool)
    out["is_on_target"]       = df["is_on_target"].astype(bool)
    out["is_blocked"]         = df["is_blocked"].astype(bool)
    out["play_pattern"]       = df["play_pattern"]
    out["shot_zone"]          = df["shot_zone"]
    out["shot_target"]        = df["shot_target"]
    out["goal_mouth_y"]       = df["goal_mouth_y"].astype("Float64")
    out["goal_mouth_z"]       = df["goal_mouth_z"].astype("Float64")
    out["blocked_x"]          = df["blocked_x"].astype("Float64")
    out["blocked_y"]          = df["blocked_y"].astype("Float64")
    out["xg_model"]           = df["xg_model"]

    # Quality / provenance
    out["record_validity"]        = _compute_validity(df)
    out["exclusion_reason"]       = _compute_exclusion_reason(df)
    out["source_file"]            = source_file
    out["extraction_version"]     = extraction_version
    out["transformation_version"] = "1.0"

    return out


def _compute_validity(df: pd.DataFrame) -> pd.Series:
    """Mark shootout shots and disallowed goals as excluded; own goals as flagged."""
    validity = pd.Series("valid", index=df.index)
    validity[df["is_shootout"].astype(bool)] = "excluded"
    validity[df["is_disallowed"].astype(bool)] = "excluded"
    validity[df["is_own_goal"].astype(bool)] = "flagged"
    return validity


def _compute_exclusion_reason(df: pd.DataFrame) -> pd.Series:
    reason = pd.Series(pd.NA, index=df.index, dtype="object")
    reason[df["is_shootout"].astype(bool)] = "shootout"
    reason[df["is_disallowed"].astype(bool)] = "disallowed_goal"
    return reason
