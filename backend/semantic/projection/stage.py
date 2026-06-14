from __future__ import annotations

from dataclasses import dataclass
from backend.core.pipeline import PipelineContext
from backend.models import Document
from backend.semantic.builders.evidence_builder import EvidenceBuilder

@dataclass(slots=True)
class OverlayProjectionStage:
    """
    Pipeline stage that derives visual overlays for the frontend without mutating
    the underlying immutable extraction truth. Generates overlays for:
    - Runtime continuation clusters
    - Fuzzy alignment clusters (indentation bands)
    - Horizontal and vertical whitespace valleys (profile analysis)
    - Stateful continuation penalty crossings
    Saves these overlays inside the snapshot metadata and saves the snapshot
    for the frontend workstation to consume.
    """
    store: any = None

    async def run(self, document: Document, context: PipelineContext) -> Document:
        overlays = []

        # 1. Fetch precomputed data from context
        containment_context = None
        runtime_clusters = []
        if context and context.metadata:
            containment_context = context.metadata.get("containment_context")
            runtime_clusters = context.metadata.get("runtime_clusters", [])

        if not containment_context:
            from backend.semantic.containment.containment_runtime import ContainmentRuntimeContext
            evidence_doc = EvidenceBuilder.build_evidence_document(document)
            containment_context = ContainmentRuntimeContext(evidence_doc.spans, document)

        # 2. Build index of pages
        page_dims = {}
        for p in document.pages:
            page_dims[p.page_index] = {
                "width": p.width or 612.0,
                "height": p.height or 792.0
            }

        # 3. Generate Runtime Continuation Cluster Overlays
        # Gather all EvidenceSpans so we can locate their geometries
        evidence_doc = EvidenceBuilder.build_evidence_document(document)
        spans_by_id = {s.id: s for s in evidence_doc.spans}

        for cluster in runtime_clusters:
            # Group spans in this cluster by page
            spans_by_page = {}
            for span_id in cluster.span_ids:
                span = spans_by_id.get(span_id)
                if span:
                    spans_by_page.setdefault(span.page, []).append(span)

            for page_idx, page_spans in spans_by_page.items():
                dims = page_dims.get(page_idx, {"width": 612.0, "height": 792.0})
                
                # Compute bounding box that envelopes all spans in this cluster on this page
                norm_x0 = min(s.bbox.x0 for s in page_spans)
                norm_y0 = min(s.bbox.y0 for s in page_spans)
                norm_x1 = max(s.bbox.x1 for s in page_spans)
                norm_y1 = max(s.bbox.y1 for s in page_spans)

                raw_x0 = norm_x0 * dims["width"]
                raw_y0 = norm_y0 * dims["height"]
                raw_x1 = norm_x1 * dims["width"]
                raw_y1 = norm_y1 * dims["height"]

                # Text preview
                combined_text = "\n".join(s.text for s in page_spans)

                overlays.append({
                    "id": f"cluster_{cluster.cluster_id}_p{page_idx}",
                    "kind": "runtime-cluster",
                    "pageIndex": page_idx,
                    "bbox": {"x0": raw_x0, "y0": raw_y0, "x1": raw_x1, "y1": raw_y1},
                    "normalizedBBox": {"x0": norm_x0, "y0": norm_y0, "x1": norm_x1, "y1": norm_y1},
                    "label": f"CLUSTER: {cluster.momentum_score:.2f}",
                    "textPreview": combined_text,
                    "confidence": cluster.continuation_confidence,
                    "metadata": {
                        "cluster_id": str(cluster.cluster_id),
                        "momentum_score": cluster.momentum_score,
                        "span_count": len(page_spans)
                    }
                })

        if containment_context:
            # 4. Generate Alignment Cluster Overlays (Vertical bands of indentation)
            for page_idx, cluster_result in containment_context.clusters.items():
                dims = page_dims.get(page_idx, {"width": 612.0, "height": 792.0})
                for idx, c in enumerate(cluster_result.clusters):
                    # Represent alignment band as a narrow vertical strip
                    mean_x0 = c.mean_x0
                    raw_x0 = max(0.0, mean_x0 - 2.0)
                    raw_x1 = min(dims["width"], mean_x0 + 2.0)
                    
                    norm_x0 = raw_x0 / dims["width"]
                    norm_x1 = raw_x1 / dims["width"]

                    overlays.append({
                        "id": f"align_{page_idx}_{idx}",
                        "kind": "alignment-cluster",
                        "pageIndex": page_idx,
                        "bbox": {"x0": raw_x0, "y0": 0.0, "x1": raw_x1, "y1": dims["height"]},
                        "normalizedBBox": {"x0": norm_x0, "y0": 0.0, "x1": norm_x1, "y1": 1.0},
                        "label": "ALIGNMENT BAND",
                        "textPreview": f"Indentation alignment band at left-coordinate {mean_x0:.1f} pt (Confidence={c.confidence:.2f})",
                        "confidence": c.confidence,
                        "metadata": {
                            "mean_x0": mean_x0,
                            "span_count": len(c.span_ids)
                        }
                    })

            # 5. Generate Whitespace Valley Overlays
            for page_idx, profile in containment_context.profiles.items():
                dims = page_dims.get(page_idx, {"width": 612.0, "height": 792.0})
                
                # Horizontal column gaps (X axis profile valleys)
                for idx, valley in enumerate(profile.x_valleys):
                    raw_x0 = valley.start
                    raw_x1 = valley.end
                    norm_x0 = raw_x0 / dims["width"]
                    norm_x1 = raw_x1 / dims["width"]

                    overlays.append({
                        "id": f"valley_x_{page_idx}_{idx}",
                        "kind": "containment-valley",
                        "pageIndex": page_idx,
                        "bbox": {"x0": raw_x0, "y0": 0.0, "x1": raw_x1, "y1": dims["height"]},
                        "normalizedBBox": {"x0": norm_x0, "y0": 0.0, "x1": norm_x1, "y1": 1.0},
                        "label": "X-VALLEY (GUTTER)",
                        "textPreview": f"Column gutter valley from {valley.start:.1f} to {valley.end:.1f} pt (severity={valley.severity:.2f})",
                        "confidence": valley.severity,
                        "metadata": {
                            "axis": "x",
                            "start": valley.start,
                            "end": valley.end
                        }
                    })

                # Vertical content spacing gaps (Y axis profile valleys)
                for idx, valley in enumerate(profile.y_valleys):
                    raw_y0 = valley.start
                    raw_y1 = valley.end
                    norm_y0 = raw_y0 / dims["height"]
                    norm_y1 = raw_y1 / dims["height"]

                    overlays.append({
                        "id": f"valley_y_{page_idx}_{idx}",
                        "kind": "containment-valley",
                        "pageIndex": page_idx,
                        "bbox": {"x0": 0.0, "y0": raw_y0, "x1": dims["width"], "y1": raw_y1},
                        "normalizedBBox": {"x0": 0.0, "y0": norm_y0, "x1": 1.0, "y1": norm_y1},
                        "label": "Y-VALLEY (SPACING)",
                        "textPreview": f"Horizontal gutter spacing valley from {valley.start:.1f} to {valley.end:.1f} pt (severity={valley.severity:.2f})",
                        "confidence": valley.severity,
                        "metadata": {
                            "axis": "y",
                            "start": valley.start,
                            "end": valley.end
                        }
                    })

            # 5.5 Generate Vector Graphics and Dividers Overlays
            for idx, g in enumerate(containment_context.containment_graphics):
                try:
                    g_page = int(g.graphic_id.split("_")[1])
                except Exception:
                    continue

                dims = page_dims.get(g_page, {"width": 612.0, "height": 792.0})
                kind = "vector-divider" if g.graphic_type in ("horizontal-divider", "vertical-divider") else "containment-graphic"

                overlays.append({
                    "id": g.graphic_id,
                    "kind": kind,
                    "pageIndex": g_page,
                    "bbox": {
                        "x0": g.bbox.x0,
                        "y0": g.bbox.y0,
                        "x1": g.bbox.x1,
                        "y1": g.bbox.y1
                    },
                    "normalizedBBox": {
                        "x0": g.bbox.x0 / dims["width"],
                        "y0": g.bbox.y0 / dims["height"],
                        "x1": g.bbox.x1 / dims["width"],
                        "y1": g.bbox.y1 / dims["height"]
                    },
                    "label": f"VEC: {g.graphic_type.upper()}",
                    "textPreview": f"Filtered vector graphics signal of type '{g.graphic_type}' (stroke_width={g.stroke_width:.1f} pt)",
                    "confidence": g.confidence,
                    "metadata": {
                        "graphic_type": g.graphic_type,
                        "stroke_width": g.stroke_width,
                        "fill_color": g.fill_color
                    }
                })

            # 5.6 PHASE 8: Generate Localized Valley Overlays (Observability)
            for page_idx, localized_vys in containment_context.localized_valleys.items():
                dims = page_dims.get(page_idx, {"width": 612.0, "height": 792.0})
                
                for idx, valley in enumerate(localized_vys):
                    raw_x0 = valley.x0
                    raw_x1 = valley.x1
                    raw_y0 = valley.y0
                    raw_y1 = valley.y1
                    
                    norm_x0 = raw_x0 / dims["width"]
                    norm_x1 = raw_x1 / dims["width"]
                    norm_y0 = raw_y0 / dims["height"]
                    norm_y1 = raw_y1 / dims["height"]

                    overlays.append({
                        "id": f"localized_valley_{page_idx}_{idx}",
                        "kind": "localized-x-valley",
                        "pageIndex": page_idx,
                        "bbox": {"x0": raw_x0, "y0": raw_y0, "x1": raw_x1, "y1": raw_y1},
                        "normalizedBBox": {"x0": norm_x0, "y0": norm_y0, "x1": norm_x1, "y1": norm_y1},
                        "label": "LOCALIZED VALLEY",
                        "textPreview": f"Local X-valley from {valley.x0:.1f} to {valley.x1:.1f} pt within Y-band {valley.y0:.1f}-{valley.y1:.1f} pt (confidence={valley.confidence:.2f})",
                        "confidence": valley.confidence,
                        "metadata": {
                            "valley_id": valley.valley_id,
                            "source_band_id": valley.source_band_id,
                            "x0": valley.x0,
                            "x1": valley.x1,
                            "y0": valley.y0,
                            "y1": valley.y1,
                            "local_context": True
                        }
                    })

            # 6. Generate Penalty Crossing Overlays
            for idx, crossing in enumerate(containment_context.penalty_crossings):
                span_a = crossing["span_a"]
                span_b = crossing["span_b"]
                penalty = crossing["penalty"]

                page_idx = span_a.page
                dims = page_dims.get(page_idx, {"width": 612.0, "height": 792.0})

                # Envelope between A and B
                norm_x0 = min(span_a.bbox.x0, span_b.bbox.x0)
                norm_x1 = max(span_a.bbox.x1, span_b.bbox.x1)
                norm_y0 = min(span_a.bbox.y0, span_b.bbox.y0)
                norm_y1 = max(span_a.bbox.y1, span_b.bbox.y1)

                raw_x0 = norm_x0 * dims["width"]
                raw_y0 = norm_y0 * dims["height"]
                raw_x1 = norm_x1 * dims["width"]
                raw_y1 = norm_y1 * dims["height"]

                # Check if this crossing specifically crossed a vector graphic
                from backend.semantic.containment.containment_penalties import ContainmentPenaltyEngine
                g_penalty = ContainmentPenaltyEngine.calculate_graphic_penalty(span_a, span_b, containment_context.containment_graphics)
                
                kind = "graphic-penalty-crossing" if g_penalty > 0.0 else "penalty-crossing"
                label = f"GRAPHIC PENALTY: {g_penalty:.2f}" if g_penalty > 0.0 else f"PENALTY: {penalty:.2f}"

                overlays.append({
                    "id": f"penalty_{page_idx}_{idx}",
                    "kind": kind,
                    "pageIndex": page_idx,
                    "bbox": {"x0": raw_x0, "y0": raw_y0, "x1": raw_x1, "y1": raw_y1},
                    "normalizedBBox": {"x0": norm_x0, "y0": norm_y0, "x1": norm_x1, "y1": norm_y1},
                    "label": label,
                    "textPreview": f"Transition penalty of {penalty:.2f} (graphic={g_penalty:.2f}) applied between: '{span_a.text[:25]}...' and '{span_b.text[:25]}...'",
                    "confidence": penalty,
                    "metadata": {
                        "span_a_id": str(span_a.id),
                        "span_b_id": str(span_b.id),
                        "penalty_value": penalty,
                        "graphic_penalty": g_penalty
                    }
                })

        # Save to document metadata
        document.metadata = dict(document.metadata or {})
        document.metadata["semantic_overlay"] = {
            "overlays": overlays,
            "diagnostics": {
                "total_reconstructed_clusters": len(runtime_clusters),
                "total_alignment_bands": sum(len(c.clusters) for c in containment_context.clusters.values()) if containment_context else 0,
                "total_valleys": sum(len(p.x_valleys) + len(p.y_valleys) for p in containment_context.profiles.values()) if containment_context else 0,
                "total_penalty_crossings": len(containment_context.penalty_crossings) if containment_context else 0,
                "total_containment_graphics": len(containment_context.containment_graphics) if containment_context else 0
            }
        }

        # 7. Write a snapshot stage6_projection.json for frontend debug consumption
        if self.store is not None:
            self.store.save_document_snapshot(f"{document.document_id}_stage6_projection", document)

        return document
