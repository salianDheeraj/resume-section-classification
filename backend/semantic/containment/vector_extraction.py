from __future__ import annotations

import uuid
import logging
from typing import Literal, Tuple, Dict, Any, List
from pydantic import BaseModel, Field
from backend.models.entities import BoundingBox

logger = logging.getLogger(__name__)

class ContainmentGraphic(BaseModel):
    """
    Ephemeral runtime data model representing filtered vector drawings that serve
    as strong probabilistic visual containment signals.
    """
    graphic_id: str
    graphic_type: Literal[
        "horizontal-divider",
        "vertical-divider",
        "filled-bar",
        "candidate-container"
    ]
    bbox: BoundingBox
    normalized_bbox: BoundingBox | None = None
    stroke_width: float
    fill_color: Tuple[float, ...] | None = None
    confidence: float
    runtime_metadata: Dict[str, Any] = Field(default_factory=dict)


class VectorDrawingExtractor:
    """
    Service to extract vector drawings from a PyMuPDF Page object, filter out
    decorative noise (underlines, borders, progress bars), and map useful structural
    dividers to ephemeral ContainmentGraphics.
    """

    @classmethod
    def extract_page_graphics(cls, page: Any) -> List[ContainmentGraphic]:
        """
        Extracts and filters graphics from a fitz.Page object.
        """
        graphics: List[ContainmentGraphic] = []
        
        try:
            drawings = page.get_drawings()
            logger.debug(f"[VectorExtraction] Page {getattr(page, 'number', 'UNKNOWN')}: Found {len(drawings)} drawings")
        except Exception as e:
            logger.error(f"[VectorExtraction] ERROR getting drawings from page: {type(e).__name__}: {e}")
            return []

        page_rect = page.rect
        page_width = float(page_rect.width) if page_rect else 612.0
        page_height = float(page_rect.height) if page_rect else 792.0
        logger.debug(f"[VectorExtraction] Page dimensions: {page_width} x {page_height}")

        for idx, d in enumerate(drawings):
            rect = d.get("rect")
            if not rect:
                logger.debug(f"[VectorExtraction] Drawing {idx}: No rect")
                continue

            # Guard: Check if coordinates exist and are not None
            try:
                if rect.x0 is None or rect.y0 is None or rect.x1 is None or rect.y1 is None:
                    logger.debug(f"[VectorExtraction] Drawing {idx}: Null coordinates - x0={rect.x0}, y0={rect.y0}, x1={rect.x1}, y1={rect.y1}")
                    continue
                x0, y0, x1, y1 = float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1)
            except (TypeError, ValueError, AttributeError) as e:
                logger.error(f"[VectorExtraction] Drawing {idx}: ERROR converting coordinates - {type(e).__name__}: {e}")
                continue
            
            # Guard: Check before math operations
            if x0 is None or y0 is None or x1 is None or y1 is None:
                logger.debug(f"[VectorExtraction] Drawing {idx}: Coordinates became None after conversion")
                continue
            
            try:
                w = x1 - x0
                h = y1 - y0
            except (TypeError, ValueError) as e:
                logger.error(f"[VectorExtraction] Drawing {idx}: ERROR calculating width/height - x0={x0}({type(x0).__name__}), x1={x1}({type(x1).__name__}): {e}")
                continue

            # 1. Ignore empty or extremely tiny points
            if w <= 0.05 and h <= 0.05:
                continue

            # 2. Suppress Full Page Borders (accidental borders running along page outer margins)
            if x0 < 20.0 and y0 < 20.0 and x1 > page_width - 20.0 and y1 > page_height - 20.0:
                continue

            # 3. Suppress decorative underlines
            # Underlines are typically very short horizontal paths directly under words
            if h <= 2.5 and w < 25.0:
                continue

            # Extract basic colors
            fill_color = d.get("fill")
            if fill_color:
                fill_color = tuple(float(c) for c in fill_color)

            stroke_width = float(d.get("width") or 1.0)

            # Helper to create normalized bounding box
            norm_bbox = BoundingBox(
                x0=max(0.0, min(1.0, x0 / page_width)),
                y0=max(0.0, min(1.0, y0 / page_height)),
                x1=max(0.0, min(1.0, x1 / page_width)),
                y1=max(0.0, min(1.0, y1 / page_height))
            )

            # 4. Categorize horizontal dividers
            if w >= 30.0 and h <= 3.0:
                # Page-wide divider gets highest confidence
                confidence = min(1.0, 0.5 + (w / page_width) * 0.5)
                graphics.append(ContainmentGraphic(
                    graphic_id=f"graphic_{page.number}_{idx}",
                    graphic_type="horizontal-divider",
                    bbox=BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1),
                    normalized_bbox=norm_bbox,
                    stroke_width=stroke_width,
                    fill_color=fill_color,
                    confidence=confidence,
                    runtime_metadata={"width": w, "height": h}
                ))
                continue

            # 5. Categorize vertical dividers
            if h >= 30.0 and w <= 3.0:
                # Column dividers
                confidence = min(1.0, 0.6 + (h / page_height) * 0.4)
                graphics.append(ContainmentGraphic(
                    graphic_id=f"graphic_{page.number}_{idx}",
                    graphic_type="vertical-divider",
                    bbox=BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1),
                    normalized_bbox=norm_bbox,
                    stroke_width=stroke_width,
                    fill_color=fill_color,
                    confidence=confidence,
                    runtime_metadata={"width": w, "height": h}
                ))
                continue

            # 6. Categorize solid filled bars (used for header highlights/shading)
            if fill_color is not None and w >= 50.0 and 3.0 < h <= 35.0:
                # Shaded section headers
                graphics.append(ContainmentGraphic(
                    graphic_id=f"graphic_{page.number}_{idx}",
                    graphic_type="filled-bar",
                    bbox=BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1),
                    normalized_bbox=norm_bbox,
                    stroke_width=stroke_width,
                    fill_color=fill_color,
                    confidence=0.85,
                    runtime_metadata={"width": w, "height": h}
                ))
                continue

            # 7. Identify container boundaries (like visual layout boxes/sidebar shading backgrounds or stroked outlines)
            if (fill_color is not None or stroke_width > 0.0) and w >= 80.0 and h >= 80.0:
                # Shaded sidebar backgrounds or card container boxes
                graphics.append(ContainmentGraphic(
                    graphic_id=f"graphic_{page.number}_{idx}",
                    graphic_type="candidate-container",
                    bbox=BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1),
                    normalized_bbox=norm_bbox,
                    stroke_width=stroke_width,
                    fill_color=fill_color,
                    confidence=0.75,
                    runtime_metadata={"width": w, "height": h}
                ))

        return graphics
