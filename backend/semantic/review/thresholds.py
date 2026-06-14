"""
Thresholds and explicit escalation rules.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from .models import ReviewSeverity


class EscalationPolicy(str, Enum):
    STOP_ON_HIGH = "stop_on_high"
    STOP_ON_CRITICAL = "stop_on_critical"
    REPORT_ALL = "report_all"


class ReviewThresholds(BaseModel):
    """Deterministic and inspectable threshold values."""

    model_config = ConfigDict(frozen=True)

    confidence_collapse_threshold: float = Field(default=0.45, ge=0.0, le=1.0)
    ambiguity_overlap_threshold: int = Field(default=2, ge=2)
    mutation_instability_threshold: int = Field(default=2, ge=1)
    structural_uncertainty_threshold: int = Field(default=1, ge=1)
    replay_inconsistency_threshold: int = Field(default=1, ge=1)
    human_conflict_threshold: int = Field(default=2, ge=2)


class EscalationRules(BaseModel):
    """Explicit rule configuration for review evaluation."""

    model_config = ConfigDict(frozen=True)

    thresholds: ReviewThresholds = Field(default_factory=ReviewThresholds)
    escalation_policy: EscalationPolicy = Field(default=EscalationPolicy.STOP_ON_HIGH)
    severity_order: list[ReviewSeverity] = Field(
        default_factory=lambda: [
            ReviewSeverity.LOW,
            ReviewSeverity.MEDIUM,
            ReviewSeverity.HIGH,
            ReviewSeverity.CRITICAL,
        ]
    )
    enabled_conditions: list[str] = Field(
        default_factory=lambda: [
            "confidence_collapse",
            "ambiguity_concentration",
            "mutation_instability",
            "structural_uncertainty",
            "replay_inconsistency",
            "human_conflict",
        ]
    )
