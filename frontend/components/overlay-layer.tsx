"use client";

import { useMemo } from "react";

import { normalizedToViewportBox } from "@/lib/overlay-mapping";
import type { OverlayItem, OverlayKind, PageSize, VisualizationMode } from "@/lib/visualization-types";

const kindStyles: Record<OverlayKind, { stroke: string; fill: string; label: string }> = {
  raw: { stroke: "#d49a6a", fill: "rgba(212, 154, 106, 0.08)", label: "RAW" },
  region: { stroke: "#62c6b3", fill: "rgba(98, 198, 179, 0.1)", label: "REGION" },
  "reading-order": { stroke: "#a686e9", fill: "rgba(166, 134, 233, 0.08)", label: "ORDER" },
  heading: { stroke: "#f0b96f", fill: "rgba(240, 185, 111, 0.08)", label: "HEADING" },
  unclassified: { stroke: "#f58a8e", fill: "rgba(245, 138, 142, 0.08)", label: "UNCLASSIFIED" },
  section: { stroke: "#2563eb", fill: "rgba(37, 99, 235, 0.2)", label: "SECTION" },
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
  const filteredOverlays = useMemo(() => {
    return overlays.filter((overlay) => {
      const isVisible = visibleKinds[overlay.kind];
      if (!isVisible) return false;
      if (visualizationMode === "semantic-sections") {
        return overlay.kind === "section";
      }
      if (visualizationMode === "child-groups") {
        return overlay.kind === "section" || overlay.kind === "region";
      }
      if (visualizationMode === "raw-regions") {
        return overlay.kind !== "section";
      }
      return true;
    });
  }, [overlays, visibleKinds, visualizationMode]);

  return (
    <svg
      className="absolute inset-0 h-full w-full"
      width={pageSize.width * zoom}
      height={pageSize.height * zoom}
      viewBox={`0 0 ${pageSize.width * zoom} ${pageSize.height * zoom}`}
      preserveAspectRatio="none"
      aria-label="Document overlays"
    >
      {filteredOverlays.map((overlay) => {
        const style = kindStyles[overlay.kind];
        const box = overlay.normalizedBBox
          ? normalizedToViewportBox(overlay.normalizedBBox, {
              width: pageSize.width * zoom,
              height: pageSize.height * zoom,
            })
          : {
              x0: overlay.bbox.x0 * zoom,
              y0: overlay.bbox.y0 * zoom,
              x1: overlay.bbox.x1 * zoom,
              y1: overlay.bbox.y1 * zoom,
              width: (overlay.bbox.x1 - overlay.bbox.x0) * zoom,
              height: (overlay.bbox.y1 - overlay.bbox.y0) * zoom,
            };
        const isSelected = selectedOverlayId === overlay.id;
        const strokeWidth = isSelected ? (overlay.kind === "section" ? 4 : 3) : overlay.kind === "section" ? 2.5 : 1.5;

        return (
          <g key={overlay.id} onClick={() => onSelectOverlay(overlay)} style={{ cursor: "pointer" }}>
            <rect
              x={box.x0}
              y={box.y0}
              width={box.width}
              height={box.height}
              fill={style.fill}
              stroke={style.stroke}
              strokeWidth={strokeWidth}
              opacity={opacity}
              rx={overlay.kind === "section" ? 6 : 3}
            />
            <rect
              x={box.x0}
              y={Math.max(0, box.y0 - 20)}
              width={Math.max(80, (overlay.label ?? style.label).length * 8 + 20)}
              height={18}
              fill={style.stroke}
              opacity={0.95}
              rx={6}
            />
            <text x={box.x0 + 10} y={Math.max(14, box.y0 - 4)} fill="#fff" fontSize="11" fontWeight="700">
              {overlay.label ?? style.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
