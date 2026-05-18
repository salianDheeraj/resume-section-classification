"""Minimal validation infrastructure - deterministic checks only."""

from enum import Enum
from typing import Optional


class ValidationMode(Enum):
    """Validation strictness level."""
    OFF = "off"
    WARNINGS = "warnings"
    STRICT = "strict"


class FailureTaxonomy:
    """Minimal taxonomy for tracking failures - deterministic only."""
    
    # Predefined failure codes
    READING_ORDER_DISCONTINUITY = "reading_order_discontinuity"
    HEADING_DETECTION_FAILURE = "heading_detection_failure"
    SECTION_BOUNDARY_VIOLATION = "section_boundary_violation"
    GEOMETRY_MISMATCH = "geometry_mismatch"
    ANCHOR_EMBEDDED_IN_CONTENT = "anchor_embedded_in_content"
    BOUNDARY_FALSE_POSITIVE = "boundary_false_positive"
    SPAN_PROVENANCE_LOSS = "span_provenance_loss"
    FRAGMENT_GEOMETRY_INVALID = "fragment_geometry_invalid"
    UNKNOWN_ERROR = "unknown_error"
    
    def __init__(self):
        self.violations: list[dict] = []
    
    def add_violation(self, code: str, message: str, severity: str = "warning"):
        """Record a deterministic violation."""
        self.violations.append({
            "code": code,
            "message": message,
            "severity": severity,
        })


def assert_invariant(
    condition: bool,
    validation_mode: Optional['ValidationMode'] = None,
    failure_code: Optional[str] = None,
    context_name: Optional[str] = None,
    message: Optional[str] = None,
    affected_ids: Optional[list] = None,
    violations_record: Optional[list] = None,
    **kwargs  # Accept additional parameters for flexibility
) -> None:
    """Deterministic invariant check with flexible parameters.
    
    Supports both simple and complex invocations for backward compatibility.
    Extra kwargs are accepted but ignored.
    """
    if not message and isinstance(validation_mode, str):
        # Simple signature: assert_invariant(condition, message)
        message = validation_mode
        validation_mode = None
    
    if not condition:
        msg = message or f"Invariant failed: {failure_code}" if failure_code else "Invariant failed"
        if validation_mode == ValidationMode.STRICT:
            raise AssertionError(msg)
        elif violations_record is not None and failure_code is not None:
            violations_record.append({
                "code": failure_code,
                "message": msg,
                "severity": "error" if validation_mode == ValidationMode.STRICT else "warning",
                "context": context_name,
                "affected_ids": affected_ids or [],
            })


__all__ = ["ValidationMode", "FailureTaxonomy", "assert_invariant"]

