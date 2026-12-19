"""Boundary checks for the reassessment's offline event scoring."""

import importlib.util
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
SPEC = importlib.util.spec_from_file_location(
    "research_feasibility", Path(__file__).parents[1] / "scripts/research_feasibility.py"
)
assert SPEC is not None and SPEC.loader is not None
review = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review)


def test_event_interval_is_left_closed_right_open() -> None:
    times = np.array([9, 10, 19, 20]) * 10**9
    scores = np.array([1.0, 0.0, 1.0, 1.0])
    result = review.score_event(times, scores, 0.5, 10 * 10**9, 20 * 10**9)
    assert result == {"endpoints": 2, "detected": True, "delay_s": 9.0}
    assert not review.score_event(times, scores, 0.5, 10 * 10**9, 19 * 10**9)["detected"]


def test_no_endpoint_is_not_a_measured_miss() -> None:
    result = review.score_event(np.array([0]), np.array([1.0]), 0.5, 1, 2)
    assert result == {"endpoints": 0, "detected": False, "delay_s": None}


def test_empirical_survivor_preserves_ties_and_is_smoothed() -> None:
    reference = np.array([1.0, 2.0, 2.0, np.nan])
    scores = review.empirical_tail(reference, np.array([0.0, 1.0, 2.0, 3.0]))
    np.testing.assert_allclose(scores, -np.log10([1, 1, 3 / 4, 1 / 4]))
    assert np.isfinite(scores).all()


def test_point_metrics_do_not_call_zero_positive_population_perfect() -> None:
    result = review.point_metrics(np.array([0, 0]), np.array([0, 0]), 0.5)
    assert result["ap"] is None
    assert result["f1"] == 0
    assert result["tn"] == 2
