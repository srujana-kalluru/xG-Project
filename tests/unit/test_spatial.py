"""Unit tests for spatial transformations (PRD §7.5)."""

import math
import pytest
from src.transformations.spatial import (
    derive_zone,
    normalise_to_attacking_direction,
    shot_angle,
    shot_distance,
    PITCH_LENGTH,
    PITCH_WIDTH,
)


class TestShotDistance:
    def test_centre_of_goal(self):
        d = shot_distance(PITCH_LENGTH, PITCH_WIDTH / 2)
        assert d == pytest.approx(0.0, abs=1e-6)

    def test_penalty_spot(self):
        d = shot_distance(108.0, 40.0)
        assert d == pytest.approx(12.0, abs=0.1)

    def test_symmetry_left_right(self):
        d1 = shot_distance(100.0, 36.0)
        d2 = shot_distance(100.0, 44.0)
        assert d1 == pytest.approx(d2, rel=1e-6)


class TestShotAngle:
    def test_centre_line_angle_positive(self):
        angle = shot_angle(102.0, 40.0)
        assert angle > 0

    def test_further_smaller_angle(self):
        angle_close = shot_angle(108.0, 40.0)
        angle_far = shot_angle(84.0, 40.0)
        assert angle_close > angle_far


class TestDeriveZone:
    def test_six_yard_box(self):
        assert derive_zone(118.0, 40.0) == "six_yard_box"

    def test_long_range(self):
        assert derive_zone(60.0, 40.0) == "long_range"

    def test_central_outside_box(self):
        assert derive_zone(90.0, 40.0) == "central_outside_box"


class TestNormalise:
    def test_left_to_right_unchanged(self):
        x, y = normalise_to_attacking_direction(100.0, 40.0, "left_to_right")
        assert (x, y) == (100.0, 40.0)

    def test_right_to_left_flipped(self):
        x, y = normalise_to_attacking_direction(20.0, 40.0, "right_to_left")
        assert x == pytest.approx(PITCH_LENGTH - 20.0)
        assert y == pytest.approx(PITCH_WIDTH - 40.0)
