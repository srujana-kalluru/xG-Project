"""
Canonical shot fact table schema (PRD §6.2).
Used to validate staged and curated datasets.
"""

from __future__ import annotations

CANONICAL_SHOT_FIELDS: dict[str, dict] = {
    # Identity
    "source_name": {"type": "str", "nullable": False},
    "source_model": {"type": "str", "nullable": True},
    "source_match_id": {"type": "str", "nullable": False},
    "source_event_id": {"type": "str", "nullable": True},
    "source_shot_id": {"type": "str", "nullable": True},
    "canonical_match_id": {"type": "str", "nullable": False},

    # Match context
    "match_date": {"type": "date", "nullable": False},
    "season": {"type": "str", "nullable": False},
    "competition": {"type": "str", "nullable": False},
    "home_team": {"type": "str", "nullable": False},
    "away_team": {"type": "str", "nullable": False},
    "venue": {"type": "str", "nullable": True},
    "home_away": {"type": "str", "nullable": False},     # "home" | "away"
    "opponent": {"type": "str", "nullable": False},

    # Team / player
    "shooting_team_id": {"type": "str", "nullable": False},
    "shooting_team_name": {"type": "str", "nullable": False},
    "shooter_id": {"type": "str", "nullable": True},
    "shooter_name": {"type": "str", "nullable": True},
    "assister_id": {"type": "str", "nullable": True},
    "assister_name": {"type": "str", "nullable": True},
    "player_position": {"type": "str", "nullable": True},

    # Time
    "period": {"type": "int", "nullable": False},
    "minute": {"type": "int", "nullable": True},
    "second": {"type": "int", "nullable": True},
    "elapsed_seconds": {"type": "float", "nullable": True},
    "stoppage_time_flag": {"type": "bool", "nullable": True},
    "extra_time_flag": {"type": "bool", "nullable": True},

    # Score / game state
    "home_score_before": {"type": "int", "nullable": True},
    "away_score_before": {"type": "int", "nullable": True},
    "manutd_score_before": {"type": "int", "nullable": True},
    "opponent_score_before": {"type": "int", "nullable": True},
    "manutd_goal_difference_before": {"type": "int", "nullable": True},
    "game_state": {"type": "str", "nullable": True},   # "leading"|"drawing"|"trailing"

    # Shot / xG
    "xg": {"type": "float", "nullable": True},
    "provider_outcome": {"type": "str", "nullable": True},
    "canonical_outcome": {"type": "str", "nullable": True},
    "is_goal": {"type": "bool", "nullable": False},
    "is_penalty": {"type": "bool", "nullable": False},
    "is_shootout": {"type": "bool", "nullable": False},
    "is_own_goal": {"type": "bool", "nullable": False},
    "is_disallowed": {"type": "bool", "nullable": True},

    # Spatial
    "raw_x": {"type": "float", "nullable": True},
    "raw_y": {"type": "float", "nullable": True},
    "attacking_x": {"type": "float", "nullable": True},
    "attacking_y": {"type": "float", "nullable": True},
    "coordinate_system": {"type": "str", "nullable": True},
    "distance": {"type": "float", "nullable": True},
    "angle": {"type": "float", "nullable": True},
    "derived_zone": {"type": "str", "nullable": True},

    # Shot detail
    "body_part": {"type": "str", "nullable": True},
    "situation": {"type": "str", "nullable": True},
    "assist_type": {"type": "str", "nullable": True},
    "assist_event_type": {"type": "str", "nullable": True},
    "first_time": {"type": "bool", "nullable": True},
    "is_header": {"type": "bool", "nullable": True},
    "is_set_piece": {"type": "bool", "nullable": True},
    "is_fast_break": {"type": "bool", "nullable": True},
    "is_volley": {"type": "bool", "nullable": True},
    "is_one_on_one": {"type": "bool", "nullable": True},
    "is_big_chance": {"type": "bool", "nullable": True},
    "is_assisted": {"type": "bool", "nullable": True},
    "is_individual_play": {"type": "bool", "nullable": True},
    "is_on_target": {"type": "bool", "nullable": True},
    "is_blocked": {"type": "bool", "nullable": True},
    "play_pattern": {"type": "str", "nullable": True},
    "shot_zone": {"type": "str", "nullable": True},
    "shot_target": {"type": "str", "nullable": True},
    "goal_mouth_y": {"type": "float", "nullable": True},
    "goal_mouth_z": {"type": "float", "nullable": True},
    "blocked_x": {"type": "float", "nullable": True},
    "blocked_y": {"type": "float", "nullable": True},
    "xg_model": {"type": "str", "nullable": True},

    # Quality / provenance
    "record_validity": {"type": "str", "nullable": False},  # "valid"|"excluded"|"flagged"
    "exclusion_reason": {"type": "str", "nullable": True},
    "source_file": {"type": "str", "nullable": True},
    "extraction_version": {"type": "str", "nullable": True},
    "transformation_version": {"type": "str", "nullable": True},
}

CANONICAL_OUTCOME_VALUES = {
    "goal", "saved", "blocked", "off_target", "woodwork", "other", "unknown",
}
