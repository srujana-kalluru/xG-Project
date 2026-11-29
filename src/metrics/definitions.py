"""
Canonical metric definitions from PRD Appendix B.
All derived metrics must trace to these formulae.
"""

# xG: sum of provider-assigned expected-goal values for selected shots
# xG/shot: total xG / number of shots with valid xG (report missing-xG coverage)
# Goals − xG: actual eligible goals minus sum of xG for the same shot population
# Conversion rate: eligible goals / eligible shots; state penalty treatment explicitly
# xG/90: total xG / minutes played-or-exposed * 90 (specify team or game-state exposure)
# Game-state xG/90: xG generated while in state / minutes spent in that state * 90
# Brier score: mean((p − y)^2) — not a pure calibration metric
# HHI: sum of squared player shares for a chosen team output (e.g. xG), indicating concentration

METRIC_DEFINITIONS: dict[str, str] = {
    "xG": "Sum of provider-assigned expected-goal values for the selected shots.",
    "xG_per_shot": "Total xG divided by number of shots with valid xG; report missing-xG coverage.",
    "goals_minus_xG": "Actual eligible goals minus sum of xG for the same shot population.",
    "conversion_rate": "Eligible goals divided by eligible shots; state penalty treatment explicitly.",
    "xG_per_90": "Total xG divided by minutes played/exposed × 90; specify team or game-state exposure.",
    "game_state_xG_per_90": "xG generated while in state divided by minutes spent in that state × 90.",
    "brier_score": "Mean squared error between shot xG probability and binary goal outcome.",
    "HHI": "Sum of squared player shares for a chosen team output, indicating concentration.",
}

GAME_STATES = ("leading", "drawing", "trailing")

TIME_BINS = [
    (0, 15),
    (16, 30),
    (31, 45),
    (46, 60),
    (61, 75),
    (76, 90),
    (90, None),   # stoppage + extra time
]

SHOT_ZONES = [
    "six_yard_box",
    "central_penalty_area",
    "left_penalty_area_channel",
    "right_penalty_area_channel",
    "central_outside_box",
    "wide_outside_box",
    "long_range",
]
