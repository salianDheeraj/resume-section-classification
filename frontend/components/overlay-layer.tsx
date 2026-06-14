"use client";

import { useMemo } from "react";
import { normalizedToViewportBox } from "@/lib/overlay-mapping";
import type { OverlayItem, OverlayKind, PageSize, VisualizationMode } from "@/lib/visualization-types";

// Centralized overlay kind config — single source of truth
export const KIND_CONFIG: Record<
  OverlayKind,
  { stroke: string; fill: string; label: string; cssVar: string }
> = {
  "heading-feature": {
    stroke: "#14B8A6",
    fill: "rgba(20,184,166,0.06)",
    label: "Heading Features",
    cssVar: "var(--kind-heading-feature)",
  },
  raw: {
    stroke: "#64748B",
    fill: "rgba(100,116,139,0.07)",
    label: "Raw",
    cssVar: "var(--kind-raw)",
  },
  region: {
    stroke: "#06B6D4",
    fill: "rgba(6,182,212,0.07)",
    label: "Region",
    cssVar: "var(--kind-region)",
  },
  "reading-order": {
    stroke: "#8B5CF6",
    fill: "rgba(139,92,246,0.07)",
    label: "Reading Order",
    cssVar: "var(--kind-order)",
  },
  heading: {
    stroke: "#F59E0B",
    fill: "rgba(245,158,11,0.07)",
    label: "Heading",
    cssVar: "var(--kind-heading)",
  },
  unclassified: {
    stroke: "#EF4444",
    fill: "rgba(239,68,68,0.07)",
    label: "Unclassified",
    cssVar: "var(--kind-unclassified)",
  },
  section: {
    stroke: "#5B8CFF",
    fill: "rgba(91,140,255,0.08)",
    label: "Section",
    cssVar: "var(--kind-section)",
  },
  "entry-interior": {
    stroke: "#22C55E",
    fill: "rgba(34,197,94,0.07)",
    label: "Entry Interior",
    cssVar: "var(--kind-interior)",
  },
  "runtime-cluster": {
    stroke: "#10B981",
    fill: "rgba(16,185,129,0.06)",
    label: "Runtime Cluster",
    cssVar: "var(--kind-runtime-cluster)",
  },
  "alignment-cluster": {
    stroke: "#8B5CF6",
    fill: "rgba(139,92,246,0.06)",
    label: "Alignment Cluster",
    cssVar: "var(--kind-alignment-cluster)",
  },
  "containment-valley": {
    stroke: "#EC4899",
    fill: "rgba(236,72,153,0.06)",
    label: "Containment Valley",
    cssVar: "var(--kind-containment-valley)",
  },
  "penalty-crossing": {
    stroke: "#EF4444",
    fill: "rgba(239,68,68,0.06)",
    label: "Penalty Crossing",
    cssVar: "var(--kind-penalty-crossing)",
  },
  "vector-divider": {
    stroke: "#F97316",
    fill: "rgba(249,115,22,0.06)",
    label: "Vector Divider",
    cssVar: "var(--kind-vector-divider)",
  },
  "containment-graphic": {
    stroke: "#3B82F6",
    fill: "rgba(59,130,246,0.06)",
    label: "Containment Graphic",
    cssVar: "var(--kind-containment-graphic)",
  },
  "graphic-penalty-crossing": {
    stroke: "#EF4444",
    fill: "rgba(239,68,68,0.12)",
    label: "Graphic Crossing",
    cssVar: "var(--kind-graphic-penalty-crossing)",
  },
  "localized-x-valley": {
    stroke: "#A855F7",
    fill: "rgba(168,85,247,0.06)",
    label: "Localized Valley",
    cssVar: "var(--kind-localized-valley)",
  },
};

type OverlayLayerProps = {
  overlays: OverlayItem[];
  pageSize: PageSize;
  zoom: number;
  visibleKinds: Record<OverlayKind, boolean>;
  opacity: number;
  selectedOverlayId: string | null;
  onSelectOverlay: (overlay: OverlayItem) => void;
  visualizationMode: VisualizationMode;
};

export function OverlayLayer({
  overlays,
  pageSize,
  zoom,
  visibleKinds,
  opacity,
  selectedOverlayId,
  onSelectOverlay,
  visualizationMode,
}: OverlayLayerProps) {
  const hasSelection = selectedOverlayId !== null;

  const filteredOverlays = useMemo(() => {
    return overlays.filter((overlay) => {
      if (!visibleKinds[overlay.kind]) return false;
      if (visualizationMode === "heading-features") return overlay.kind === "heading-feature";
      if (visualizationMode === "semantic-sections") return overlay.kind === "section" || overlay.kind === "containment-valley" || overlay.kind === "vector-divider" || overlay.kind === "containment-graphic" || overlay.kind === "graphic-penalty-crossing" || overlay.kind === "penalty-crossing";
      if (visualizationMode === "child-groups") return overlay.kind === "section" || overlay.kind === "region" || overlay.kind === "alignment-cluster" || overlay.kind === "vector-divider" || overlay.kind === "containment-graphic";
      if (visualizationMode === "raw-regions") return overlay.kind !== "section" && overlay.kind !== "runtime-cluster" && overlay.kind !== "graphic-penalty-crossing";
      if (visualizationMode === "entry-structure") return overlay.kind === "entry-interior" || overlay.kind === "section" || overlay.kind === "runtime-cluster" || overlay.kind === "penalty-crossing" || overlay.kind === "graphic-penalty-crossing" || overlay.kind === "vector-divider" || overlay.kind === "containment-graphic";
      return true;
    });
  }, [overlays, visibleKinds, visualizationMode]);

  const svgWidth = pageSize.width * zoom;
  const svgHeight = pageSize.height * zoom;

  return (
    <svg
      style={{
        position: "absolute",
        inset: 0,
        width: "100%",
        height: "100%",
        pointerEvents: "none",
      }}
      width={svgWidth}
      height={svgHeight}
      viewBox={`0 0 ${svgWidth} ${svgHeight}`}
      preserveAspectRatio="none"
      aria-label="Document overlay annotations"
    >
      {/* Global dim filter when something is selected */}
      <defs>
        <filter id="overlay-dim">
          <feColorMatrix type="saturate" values="0.3" />
        </filter>
      </defs>

      {filteredOverlays.map((overlay) => {
        const config = KIND_CONFIG[overlay.kind];
        const isSelected = selectedOverlayId === overlay.id;
        const isDimmed = hasSelection && !isSelected;

        const box = overlay.normalizedBBox
          ? normalizedToViewportBox(overlay.normalizedBBox, { width: svgWidth, height: svgHeight })
          : {
              x0: overlay.bbox.x0 * zoom,
              y0: overlay.bbox.y0 * zoom,
              x1: overlay.bbox.x1 * zoom,
              y1: overlay.bbox.y1 * zoom,
              width: (overlay.bbox.x1 - overlay.bbox.x0) * zoom,
              height: (overlay.bbox.y1 - overlay.bbox.y0) * zoom,
            };

        const strokeColor = isSelected ? "#5B8CFF" : config.stroke;
        const fillColor = isSelected ? "rgba(91,140,255,0.12)" : config.fill;
        const strokeWidth = isSelected ? 2 : overlay.kind === "section" ? 1.5 : 1;
        const globalOpacity = isDimmed ? opacity * 0.3 : opacity;

        const labelText = overlay.label ?? config.label;

        return (
          <g
            key={overlay.id}
            onClick={(e) => {
              e.stopPropagation();
              onSelectOverlay(overlay);
            }}
            className={`overlay-group ${isSelected ? "selected" : ""}`}
            style={{
              cursor: "pointer",
              pointerEvents: "all",
              opacity: globalOpacity,
            }}
            role="button"
            aria-label={`${config.label}: ${labelText}`}
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onSelectOverlay(overlay);
              }
            }}
          >
            {/* Main bounding box */}
            <rect
              x={box.x0}
              y={box.y0}
              width={box.width}
              height={box.height}
              fill={fillColor}
              stroke={strokeColor}
              strokeWidth={strokeWidth}
              rx={overlay.kind === "section" ? 3 : 2}
              style={{ transition: "all 0.1s" }}
            />

            {/* Selected: accent ring */}
            {isSelected && (
              <rect
                x={box.x0 - 1}
                y={box.y0 - 1}
                width={box.width + 2}
                height={box.height + 2}
                fill="none"
                stroke="rgba(91,140,255,0.4)"
                strokeWidth={1}
                rx={overlay.kind === "section" ? 4 : 3}
              />
            )}

            {/* Label tag — shown on hover or when selected */}
            <g
              className="overlay-label"
              style={{ pointerEvents: "none" }}
            >
              {/* Tag background */}
              <rect
                x={box.x0}
                y={Math.max(1, box.y0 - 18)}
                width={labelText.length * 7 + 14}
                height={16}
                fill={strokeColor}
                rx={3}
              />
              {/* Tag text */}
              <text
                x={box.x0 + 7}
                y={Math.max(12, box.y0 - 5)}
                fill="#fff"
                fontSize="9.5"
                fontWeight="600"
                letterSpacing="0.04em"
                fontFamily="var(--font-body), Inter, sans-serif"
              >
                {labelText}
              </text>
            </g>
          </g>
        );
      })}
    </svg>
  );
}
