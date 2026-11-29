"""
Spatial transformations — distance, angle, zone derivation (PRD §7.5).

Coordinate conventions MUST be verified per source before calling these functions.
Do not assume attacking-direction normalisation or identical pitch dimensions.
Preserve raw_x/raw_y; write canonical attacking_x/attacking_y only after validation.
"""

from __future__ import annotations

import math

# Default StatsBomb pitch geometry (must be verified per source)
PITCH_LENGTH = 120.0   # yards
PITCH_WIDTH = 80.0     # yards
GOAL_WIDTH = 8.0       # yards
GOAL_Y_LEFT = (PITCH_WIDTH - GOAL_WIDTH) / 2    # 36.0
GOAL_Y_RIGHT = (PITCH_WIDTH + GOAL_WIDTH) / 2   # 44.0
GOAL_X_ATTACKING = PITCH_LENGTH                  # attacking end line x


def shot_distance(x: float, y: float) -> float:
    """Euclidean distance from shot location to centre of goal (yards)."""
    goal_centre_x = GOAL_X_ATTACKING
    goal_centre_y = PITCH_WIDTH / 2
    return math.sqrt((x - goal_centre_x) ** 2 + (y - goal_centre_y) ** 2)


def shot_angle(x: float, y: float) -> float:
    """
    Angle subtended by the goal from the shot location (radians).
    Uses the two goalposts as the reference points.
    """
    gp1 = (GOAL_X_ATTACKING, GOAL_Y_LEFT)
    gp2 = (GOAL_X_ATTACKING, GOAL_Y_RIGHT)

    a = math.sqrt((x - gp1[0]) ** 2 + (y - gp1[1]) ** 2)
    b = math.sqrt((x - gp2[0]) ** 2 + (y - gp2[1]) ** 2)
    c = GOAL_WIDTH

    if a == 0 or b == 0:
        return math.pi / 2

    cos_angle = (a**2 + b**2 - c**2) / (2 * a * b)
    cos_angle = max(-1.0, min(1.0, cos_angle))
    return math.acos(cos_angle)


def derive_zone(x: float, y: float) -> str:
    """
    Map attacking coordinates to a named shot zone (PRD §7.5).
    Zones are convenience fields; raw coordinates must be retained.
    """
    if x >= 114.0 and 30.0 <= y <= 50.0:
        return "six_yard_box"
    if x >= 102.0 and 18.0 <= y <= 62.0:
        if x >= 114.0:
            return "six_yard_box"
        if y < 36.0:
            return "left_penalty_area_channel"
        if y > 44.0:
            return "right_penalty_area_channel"
        return "central_penalty_area"
    if x >= 102.0:
        return "left_penalty_area_channel" if y < 40.0 else "right_penalty_area_channel"
    if x >= 84.0:
        if 18.0 <= y <= 62.0:
            return "central_outside_box"
        return "wide_outside_box"
    return "long_range"


def normalise_to_attacking_direction(
    x: float,
    y: float,
    attacking_direction: str,  # "left_to_right" | "right_to_left"
) -> tuple[float, float]:
    """
    Convert raw coordinates to canonical attacking-left-to-right frame.
    Validate the source's coordinate convention before applying.
    """
    if attacking_direction == "left_to_right":
        return x, y
    if attacking_direction == "right_to_left":
        return PITCH_LENGTH - x, PITCH_WIDTH - y
    raise ValueError(f"Unknown attacking_direction: {attacking_direction!r}")
