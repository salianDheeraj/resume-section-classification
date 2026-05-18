from __future__ import annotations

import logging
import math
from typing import Iterable, Sequence

from backend.models import BoundingBox

LOGGER = logging.getLogger(__name__)


class RotationRejectedError(ValueError):
    pass


def bbox_from_sequence(values: Sequence[float]) -> BoundingBox:
    if len(values) != 4:
        raise ValueError(f"bbox must contain 4 values, got {len(values)}")
    bbox = BoundingBox(x0=float(values[0]), y0=float(values[1]), x1=float(values[2]), y1=float(values[3]))
    validate_bbox(bbox)
    return bbox


def validate_bbox(bbox: BoundingBox) -> None:
    values = (bbox.x0, bbox.y0, bbox.x1, bbox.y1)
    if not all(math.isfinite(value) for value in values):
        raise ValueError(f"bbox contains non-finite values: {bbox}")
    if bbox.x1 < bbox.x0 or bbox.y1 < bbox.y0:
        raise ValueError(f"bbox has inverted coordinates: {bbox}")
    if bbox.x1 == bbox.x0 or bbox.y1 == bbox.y0:
        raise ValueError(f"bbox has zero area: {bbox}")


def bbox_union(bboxes: Iterable[BoundingBox]) -> BoundingBox | None:
    items = [bbox for bbox in bboxes if bbox is not None]
    if not items:
        return None
    return BoundingBox(
        x0=min(bbox.x0 for bbox in items),
        y0=min(bbox.y0 for bbox in items),
        x1=max(bbox.x1 for bbox in items),
        y1=max(bbox.y1 for bbox in items),
    )


def normalize_coordinate(value: float, extent: float) -> float:
    if extent <= 0:
        raise ValueError(f"page extent must be positive, got {extent}")
    return value / extent


def normalize_bbox(bbox: BoundingBox, *, page_width: float, page_height: float) -> BoundingBox:
    validate_page_dimensions(page_width=page_width, page_height=page_height)
    normalized = BoundingBox(
        x0=normalize_coordinate(bbox.x0, page_width),
        y0=normalize_coordinate(bbox.y0, page_height),
        x1=normalize_coordinate(bbox.x1, page_width),
        y1=normalize_coordinate(bbox.y1, page_height),
    )
    validate_bbox(normalized)
    return normalized


def collect_bbox_geometry_issues(
    bbox: BoundingBox,
    *,
    page_width: float | None = None,
    page_height: float | None = None,
    normalized: bool = False,
) -> list[str]:
    issues: list[str] = []
    values = (bbox.x0, bbox.y0, bbox.x1, bbox.y1)
    if not all(math.isfinite(value) for value in values):
        issues.append("non_finite_coordinates")
    if bbox.x1 < bbox.x0:
        issues.append("inverted_x_coordinates")
    if bbox.y1 < bbox.y0:
        issues.append("inverted_y_coordinates")
    if bbox.x1 == bbox.x0 or bbox.y1 == bbox.y0:
        issues.append("zero_area_bbox")

    if normalized:
        for name, value in (("x0", bbox.x0), ("y0", bbox.y0), ("x1", bbox.x1), ("y1", bbox.y1)):
            if value < 0.0 or value > 1.0:
                issues.append(f"normalized_coordinate_out_of_range:{name}={value:.6f}")

    if page_width is not None and page_height is not None:
        if bbox.x0 < 0 or bbox.y0 < 0:
            issues.append("negative_coordinate")
        if bbox.x1 > page_width or bbox.y1 > page_height:
            issues.append("out_of_page_bounds")

    return issues


def validate_normalized_bbox(bbox: BoundingBox) -> None:
    issues = collect_bbox_geometry_issues(bbox, normalized=True)
    if issues:
        raise ValueError(f"normalized bbox failed validation: {issues}; bbox={bbox}")


def validate_bbox_within_page(bbox: BoundingBox, *, page_width: float, page_height: float) -> None:
    issues = collect_bbox_geometry_issues(bbox, page_width=page_width, page_height=page_height)
    if issues:
        raise ValueError(f"bbox outside page bounds: {issues}; bbox={bbox}; page=({page_width}, {page_height})")


def validate_page_dimensions(*, page_width: float, page_height: float) -> None:
    if page_width <= 0 or page_height <= 0:
        raise ValueError(f"page dimensions must be positive, got width={page_width}, height={page_height}")
    if not math.isfinite(page_width) or not math.isfinite(page_height):
        raise ValueError(f"page dimensions must be finite, got width={page_width}, height={page_height}")


def reject_rotation(rotation: int, *, page_index: int) -> None:
    if rotation % 360 != 0:
        raise RotationRejectedError(f"page {page_index} has rotation {rotation}; rotated pages are not supported")


def normalize_bbox_recorded(
    bbox: BoundingBox,
    *,
    page_width: float,
    page_height: float,
    stage: str = "normalization",
) -> tuple[BoundingBox, dict]:
    """
    Normalize bbox coordinates from PDF space to [0, 1] range.
    
    Returns:
        (normalized_bbox, record_dict) where record contains transform details
    """
    validate_page_dimensions(page_width=page_width, page_height=page_height)
    
    normalized = normalize_bbox(bbox, page_width=page_width, page_height=page_height)
    
    # Simple record format for minimal tracking
    record = {
        "stage": stage,
        "input_bbox": bbox.model_dump(),
        "output_bbox": normalized.model_dump(),
        "page_width": page_width,
        "page_height": page_height,
    }
    
    return normalized, record
