"""Regression tests for direction labels and ambiguous price ranges."""

from datetime import datetime, timezone

import pytest

from prediction_range import evaluate_prediction
from prediction_range import Prediction


@pytest.mark.parametrize(
    ("direction", "high", "low", "expected", "outcome"),
    [
        ("BULLISH", 2402.0, 2399.8, "BULLISH", "target_hit"),
        ("BEARISH", 2400.2, 2398.0, "BEARISH", "target_hit"),
        ("BULLISH", 2400.2, 2398.5, "BEARISH", "stop_hit"),
        ("BEARISH", 2401.5, 2399.8, "BULLISH", "stop_hit"),
        ("BEARISH", 2402.0, 2398.0, "NEUTRAL", "conflicted_target_and_stop"),
    ],
)
def test_range_direction_and_outcome(direction, high, low, expected, outcome):
    now = datetime.now(timezone.utc)
    bullish = direction == "BULLISH"
    prediction = Prediction(
        symbol="XAUUSD", timeframe="H1", source="test", prediction_type="test",
        direction=direction, confidence=0.5, reasoning="synthetic fixture",
        entry_price=2400.0, target_price=2402.0 if bullish else 2398.0,
        target_pips=200, stop_price=2398.5 if bullish else 2401.5,
        estimated_hours=2, time_range_min_hours=1, time_range_max_hours=4,
        created_at=now,
    )
    result = evaluate_prediction(prediction, high, low, 2400.0, now, pip_size=0.01)
    assert result.actual_direction == expected
    assert result.outcome_type == outcome

@pytest.mark.parametrize(("high", "low", "pip"), [(1, 2, 0.01), (2, 1, 0), (float("nan"), 1, 0.01), (2, 1, float("inf"))])
def test_reject_invalid_ranges(high, low, pip):
    now = datetime.now(timezone.utc)
    prediction = Prediction(symbol="TEST", timeframe="H1", source="test", prediction_type="test",
        direction="BULLISH", confidence=0.5, reasoning="synthetic fixture",
        entry_price=1.5, target_price=2, target_pips=50, estimated_hours=2,
        time_range_min_hours=1, time_range_max_hours=4, created_at=now)
    with pytest.raises(ValueError):
        evaluate_prediction(prediction, high, low, 1.5, now, pip_size=pip)
