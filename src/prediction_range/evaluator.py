"""Prediction evaluation logic and scoring rules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from math import isfinite

from .models import Prediction, PredictionEvaluation


@dataclass(frozen=True)
class ProgressSnapshot:
    """Observed progress metrics from prediction creation until check time."""

    favorable_pips: float
    adverse_pips: float
    progress_pct: float
    target_reached: bool
    stop_reached: bool


def hit_target(prediction: Prediction, current_price: float) -> bool:
    """Return True when current price has reached target in predicted direction."""
    if prediction.direction == "BULLISH":
        return current_price >= prediction.target_price
    return current_price <= prediction.target_price


def hit_stop(prediction: Prediction, current_price: float) -> bool:
    """Return True when current price has breached the invalidation level."""
    if prediction.stop_price is None:
        return False
    if prediction.direction == "BULLISH":
        return current_price <= prediction.stop_price
    return current_price >= prediction.stop_price


def should_evaluate(prediction: Prediction, now: datetime, current_price: float) -> bool:
    """Return True when prediction is ready for evaluation."""
    now_utc = now.astimezone(timezone.utc)
    if prediction.evaluate_after and now_utc < prediction.evaluate_after:
        return False
    if hit_target(prediction, current_price):
        return True
    if hit_stop(prediction, current_price):
        return True
    if _is_structurally_invalidated(prediction, current_price):
        return True
    if prediction.expires_at and now_utc >= prediction.expires_at:
        return True
    return False


def prediction_progress_snapshot(
    prediction: Prediction,
    period_high: float,
    period_low: float,
    *,
    pip_size: float,
) -> ProgressSnapshot:
    """Compute favorable/adverse movement and target progress percentage."""
    if not all(isfinite(value) for value in (period_high, period_low, pip_size, prediction.entry_price, prediction.target_price, prediction.target_pips)):
        raise ValueError("Prices and pip size must be finite")
    if pip_size <= 0 or period_low > period_high:
        raise ValueError("Pip size must be positive and low must not exceed high")
    if prediction.stop_price is not None and not isfinite(prediction.stop_price):
        raise ValueError("Stop price must be finite")
    if prediction.direction == "BULLISH":
        valid_levels = prediction.target_price > prediction.entry_price and (prediction.stop_price is None or prediction.stop_price < prediction.entry_price)
    else:
        valid_levels = prediction.target_price < prediction.entry_price and (prediction.stop_price is None or prediction.stop_price > prediction.entry_price)
    if not valid_levels:
        raise ValueError("Target and stop must be on the correct sides of entry")
    favorable, adverse = _pip_movements(prediction, period_high, period_low, pip_size)
    target_reached = _target_hit(prediction, period_high, period_low)
    stop_reached = _stop_hit(prediction, period_high, period_low)
    progress_pct = _progress_pct(favorable, prediction.target_pips)
    return ProgressSnapshot(
        favorable_pips=favorable,
        adverse_pips=adverse,
        progress_pct=progress_pct,
        target_reached=target_reached,
        stop_reached=stop_reached,
    )


def evaluate_prediction(
    prediction: Prediction,
    period_high: float,
    period_low: float,
    current_price: float,
    evaluated_at: datetime,
    *,
    pip_size: float,
) -> PredictionEvaluation:
    """Evaluate one prediction from observed high/low since creation."""
    if not isfinite(current_price) or evaluated_at.utcoffset() is None:
        raise ValueError("Current price must be finite and evaluated_at must be timezone-aware")
    snapshot = prediction_progress_snapshot(prediction, period_high, period_low, pip_size=pip_size)
    favorable = snapshot.favorable_pips
    adverse = snapshot.adverse_pips
    target_reached = snapshot.target_reached
    stop_reached = snapshot.stop_reached
    structurally_invalidated = _is_structurally_invalidated(prediction, current_price)
    was_correct = target_reached and not stop_reached
    accuracy_score = _accuracy_score(target_reached, stop_reached)
    outcome_type = _classify_outcome_type(
        target_reached=target_reached,
        stop_reached=stop_reached,
        structurally_invalidated=structurally_invalidated,
        favorable_pips=favorable,
        adverse_pips=adverse,
    )
    actual_direction = _actual_direction(prediction.direction, favorable, adverse)
    failure_reason = _classify_failure_reason(
        target_reached=target_reached,
        stop_reached=stop_reached,
        structurally_invalidated=structurally_invalidated,
        favorable_pips=favorable,
        adverse_pips=adverse,
        target_pips=prediction.target_pips,
    )
    evaluation_notes = _evaluation_notes(
        target_reached=target_reached,
        stop_reached=stop_reached,
        favorable_pips=favorable,
        target_pips=prediction.target_pips,
        failure_reason=failure_reason,
        outcome_type=outcome_type,
    )
    return PredictionEvaluation(
        actual_direction=actual_direction,
        actual_high_price=period_high,
        actual_low_price=period_low,
        actual_pips_favorable=favorable,
        actual_pips_adverse=adverse,
        was_correct=was_correct,
        hit_target=target_reached,
        hit_stop=stop_reached,
        accuracy_score=accuracy_score,
        evaluated_at=evaluated_at.astimezone(timezone.utc),
        evaluation_notes=evaluation_notes,
        failure_reason=failure_reason,
        outcome_type=outcome_type,
    )


def _progress_pct(favorable_pips: float, target_pips: float) -> float:
    """Return bounded favorable progress toward target in percentage terms."""
    if target_pips <= 0:
        return 0.0
    progress = (favorable_pips / target_pips) * 100.0
    return round(max(0.0, min(100.0, progress)), 2)


def _pip_movements(
    prediction: Prediction,
    period_high: float,
    period_low: float,
    pip: float,
) -> tuple[float, float]:
    """Calculate favorable and adverse movement in pips."""
    if prediction.direction == "BULLISH":
        favorable = max(0.0, (period_high - prediction.entry_price) / pip)
        adverse = max(0.0, (prediction.entry_price - period_low) / pip)
        return round(favorable, 2), round(adverse, 2)
    favorable = max(0.0, (prediction.entry_price - period_low) / pip)
    adverse = max(0.0, (period_high - prediction.entry_price) / pip)
    return round(favorable, 2), round(adverse, 2)


def _target_hit(prediction: Prediction, period_high: float, period_low: float) -> bool:
    """Check whether target was reached within observed range."""
    if prediction.direction == "BULLISH":
        return period_high >= prediction.target_price
    return period_low <= prediction.target_price


def _stop_hit(prediction: Prediction, period_high: float, period_low: float) -> bool:
    """Check whether stop was reached within observed range."""
    if prediction.stop_price is None:
        return False
    if prediction.direction == "BULLISH":
        return period_low <= prediction.stop_price
    return period_high >= prediction.stop_price


def _accuracy_score(
    target_reached: bool,
    stop_reached: bool,
) -> float:
    """Return strict score in [0,1]: only clean target-hit outcomes score 1."""
    if target_reached and not stop_reached:
        return 1.0
    return 0.0


def _actual_direction(direction: str, favorable_pips: float, adverse_pips: float) -> str:
    """Label the larger price excursion, accounting for prediction direction.

    This describes the range balance, not the closing price or the order of moves.
    """
    if favorable_pips == adverse_pips:
        return "NEUTRAL"
    if favorable_pips > adverse_pips:
        return direction
    return "BEARISH" if direction == "BULLISH" else "BULLISH"


def _evaluation_notes(
    target_reached: bool,
    stop_reached: bool,
    favorable_pips: float,
    target_pips: float,
    failure_reason: str | None,
    outcome_type: str,
) -> str:
    """Return a short explanation of why a prediction passed or failed."""
    if outcome_type in {"target_hit", "stop_hit", "structural_invalidated", "conflicted_target_and_stop"}:
        return outcome_type
    if favorable_pips <= 0:
        return f"{outcome_type}:{failure_reason or 'pattern_quality_overestimated'}"

    if target_pips <= 0:
        return f"{outcome_type}:{failure_reason or 'pattern_quality_overestimated'}"

    progress_pct = int(max(0.0, min(1.0, favorable_pips / target_pips)) * 100)
    if failure_reason:
        return f"{outcome_type}:{failure_reason}:{progress_pct}pct_progress"
    return f"{outcome_type}:pattern_quality_overestimated:{progress_pct}pct_progress"


def _classify_outcome_type(
    *,
    target_reached: bool,
    stop_reached: bool,
    structurally_invalidated: bool,
    favorable_pips: float,
    adverse_pips: float,
) -> str:
    """Classify a finalized prediction into one explicit outcome bucket."""
    if target_reached and not stop_reached:
        return "target_hit"
    if stop_reached and not target_reached:
        return "stop_hit"
    if target_reached and stop_reached:
        return "conflicted_target_and_stop"
    if structurally_invalidated:
        return "structural_invalidated"
    if favorable_pips > adverse_pips:
        return "time_expired_profit"
    return "time_expired_loss"


def _classify_failure_reason(
    *,
    target_reached: bool,
    stop_reached: bool,
    structurally_invalidated: bool,
    favorable_pips: float,
    adverse_pips: float,
    target_pips: float,
) -> str | None:
    """Map failed predictions to a single root-cause taxonomy label."""
    if target_reached and not stop_reached:
        return None
    if target_reached and stop_reached:
        return "confluence_conflict_or_stale_input"
    if structurally_invalidated:
        return "invalidated_before_target"
    if stop_reached:
        progress = favorable_pips / target_pips if target_pips > 0 else 0.0
        if progress >= 0.6:
            return "stop_too_tight"
        if adverse_pips > favorable_pips:
            return "entry_timing_error"
        return "invalidated_before_target"

    if favorable_pips <= 0 and adverse_pips <= 0:
        return "data_freshness_latency_issue"
    if target_pips > 0:
        progress = favorable_pips / target_pips
        if progress >= 0.7:
            return "target_too_ambitious"
    if adverse_pips > favorable_pips:
        return "regime_mismatch"
    return "pattern_quality_overestimated"


def _is_structurally_invalidated(prediction: Prediction, current_price: float) -> bool:
    """Early-fail breakout predictions when adverse move reaches half the stop distance."""
    if prediction.stop_price is None:
        return False
    if (prediction.prediction_type or "").upper() != "BREAKOUT":
        return False

    stop_distance = abs(prediction.entry_price - prediction.stop_price)
    if stop_distance <= 0:
        return False

    if prediction.direction == "BULLISH":
        adverse_distance = max(0.0, prediction.entry_price - current_price)
    else:
        adverse_distance = max(0.0, current_price - prediction.entry_price)

    return adverse_distance >= (stop_distance * 0.5)

