"""Prediction data models used by Phase 11 tracking and accuracy logic."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

VALID_DIRECTIONS: set[str] = {"BULLISH", "BEARISH"}
VALID_FAILURE_REASONS: set[str] = {
    "regime_mismatch",
    "news_shock_override",
    "pattern_quality_overestimated",
    "entry_timing_error",
    "target_too_ambitious",
    "stop_too_tight",
    "confluence_conflict_or_stale_input",
    "data_freshness_latency_issue",
    "invalidated_before_target",
}

VALID_OUTCOME_TYPES: set[str] = {
    "target_hit",
    "stop_hit",
    "time_expired_profit",
    "time_expired_loss",
    "structural_invalidated",
    "conflicted_target_and_stop",
}


@dataclass
class PredictionCheckpoint:
    """Interim progress snapshot captured before final prediction evaluation."""

    status: str
    progress_pct: float
    favorable_pips: float
    adverse_pips: float
    checkpointed_at: datetime
    checkpoint_price: Optional[float] = None
    checkpoint_band: Optional[int] = None
    notes: str = ""

    def __post_init__(self) -> None:
        """Validate checkpoint metric ranges and optional band values."""
        self.progress_pct = float(max(0.0, min(100.0, self.progress_pct)))
        if self.favorable_pips < 0 or self.adverse_pips < 0:
            raise ValueError("checkpoint pips cannot be negative")
        if self.checkpoint_band is not None and self.checkpoint_band <= 0:
            raise ValueError("checkpoint_band must be a positive integer")


@dataclass
class Prediction:
    """Represents one directional market prediction and its lifecycle state."""

    symbol: str
    timeframe: str
    source: str
    prediction_type: str
    direction: str
    confidence: float
    reasoning: str
    entry_price: float
    target_price: float
    target_pips: float
    estimated_hours: int
    time_range_min_hours: int
    time_range_max_hours: int
    stop_price: Optional[float] = None
    stop_distance_pips: Optional[float] = None
    stop_atr_multiple: Optional[float] = None
    pattern_type: Optional[str] = None
    pattern_stars: Optional[int] = None
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    evaluate_after: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    actual_direction: Optional[str] = None
    actual_high_price: Optional[float] = None
    actual_low_price: Optional[float] = None
    actual_pips_favorable: Optional[float] = None
    actual_pips_adverse: Optional[float] = None
    was_correct: Optional[bool] = None
    hit_target: Optional[bool] = None
    hit_stop: Optional[bool] = None
    accuracy_score: Optional[float] = None
    evaluated_at: Optional[datetime] = None
    evaluation_notes: Optional[str] = None
    failure_reason: Optional[str] = None
    outcome_type: Optional[str] = None
    checkpoint_status: Optional[str] = None
    checkpoint_progress_pct: Optional[float] = None
    checkpoint_favorable_pips: Optional[float] = None
    checkpoint_adverse_pips: Optional[float] = None
    checkpoint_price: Optional[float] = None
    checkpoint_band: Optional[int] = None
    checkpoint_notes: Optional[str] = None
    checkpointed_at: Optional[datetime] = None
    quality_score: Optional[float] = None
    # ─── Master Spec v2.0 — Section 10 fields ────────────────────────────────
    strategy_name: Optional[str] = None         # Strategy that generated this prediction
    session_name: Optional[str] = None          # Active killzone at prediction time
    killzone_active: Optional[str] = None       # Which killzone was active (LONDON_KZ, NY_AM_KZ, etc.)
    macro_regime: Optional[str] = None          # RISK_ON | RISK_OFF | GEOPOLITICAL | etc.
    macro_bias_aligned: Optional[bool] = None   # 1=macro aligned with signal direction, 0=not
    gate_rejected_at: Optional[str] = None      # Which gate blocked it (or NULL if traded)
    ai_validation: Optional[str] = None         # APPROVED/VETOED/REDUCE_SIZE
    confluence_strategies: Optional[str] = None # JSON array of strategies that agreed

    def __post_init__(self) -> None:
        """Validate invariants for prediction shape and value ranges."""
        if 1.0 < float(self.confidence) <= 100.0:
            self.confidence = float(self.confidence) / 100.0
        self.timeframe = (self.timeframe or "UNKNOWN").upper()
        if self.direction not in VALID_DIRECTIONS:
            raise ValueError(f"Invalid direction: {self.direction}")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be in [0, 1]")
        if self.target_pips <= 0:
            raise ValueError("target_pips must be > 0")
        if self.estimated_hours < 0 or self.time_range_min_hours < 0 or self.time_range_max_hours < 0:
            raise ValueError("time estimates must be non-negative")
        if self.time_range_min_hours > self.estimated_hours:
            raise ValueError("time_range_min_hours cannot exceed estimated_hours")
        if self.estimated_hours > self.time_range_max_hours:
            raise ValueError("estimated_hours cannot exceed time_range_max_hours")
        if self.pattern_stars is not None and not 1 <= self.pattern_stars <= 5:
            raise ValueError("pattern_stars must be in [1, 5]")
        if self.evaluate_after and self.evaluate_after < self.created_at:
            raise ValueError("evaluate_after cannot be earlier than created_at")
        if self.expires_at and self.expires_at < self.created_at:
            raise ValueError("expires_at cannot be earlier than created_at")
        if self.evaluate_after and self.expires_at and self.evaluate_after > self.expires_at:
            raise ValueError("evaluate_after cannot be later than expires_at")
        if self.failure_reason and self.failure_reason not in VALID_FAILURE_REASONS:
            raise ValueError(f"Invalid failure_reason: {self.failure_reason}")
        if self.outcome_type and self.outcome_type not in VALID_OUTCOME_TYPES:
            raise ValueError(f"Invalid outcome_type: {self.outcome_type}")
        if self.checkpoint_progress_pct is not None:
            self.checkpoint_progress_pct = float(max(0.0, min(100.0, self.checkpoint_progress_pct)))
        if self.checkpoint_favorable_pips is not None and self.checkpoint_favorable_pips < 0:
            raise ValueError("checkpoint_favorable_pips cannot be negative")
        if self.checkpoint_adverse_pips is not None and self.checkpoint_adverse_pips < 0:
            raise ValueError("checkpoint_adverse_pips cannot be negative")
        if self.checkpoint_band is not None and self.checkpoint_band <= 0:
            raise ValueError("checkpoint_band must be > 0")

    @property
    def is_evaluated(self) -> bool:
        """Return True when evaluation fields were populated."""
        return self.evaluated_at is not None


@dataclass
class PredictionEvaluation:
    """Outcome produced by evaluation logic for a prediction."""

    actual_direction: str
    actual_high_price: float
    actual_low_price: float
    actual_pips_favorable: float
    actual_pips_adverse: float
    was_correct: bool
    hit_target: bool
    hit_stop: bool
    accuracy_score: float
    evaluated_at: datetime
    evaluation_notes: str = ""
    failure_reason: Optional[str] = None
    outcome_type: Optional[str] = None

    def __post_init__(self) -> None:
        """Validate score range and movement values."""
        if self.actual_direction not in {"BULLISH", "BEARISH", "NEUTRAL"}:
            raise ValueError(f"Invalid actual_direction: {self.actual_direction}")
        if 1.0 < float(self.accuracy_score) <= 100.0:
            self.accuracy_score = float(self.accuracy_score) / 100.0
        if not 0.0 <= self.accuracy_score <= 1.0:
            raise ValueError("accuracy_score must be in [0, 1]")
        if self.actual_pips_favorable < 0 or self.actual_pips_adverse < 0:
            raise ValueError("pip values cannot be negative")
        if self.failure_reason and self.failure_reason not in VALID_FAILURE_REASONS:
            raise ValueError(f"Invalid failure_reason: {self.failure_reason}")
        if self.outcome_type and self.outcome_type not in VALID_OUTCOME_TYPES:
            raise ValueError(f"Invalid outcome_type: {self.outcome_type}")


