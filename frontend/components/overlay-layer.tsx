"use client";

import { useMemo } from "react";

import { normalizedToViewportBox } from "@/lib/overlay-mapping";
import type { OverlayItem, OverlayKind, PageSize } from "@/lib/visualization-types";

const kindStyles: Record<OverlayKind, { stroke: string; fill: string; label: string }> = {
  raw: { stroke: "#d49a6a", fill: "rgba(212, 154, 106, 0.14)", label: "RAW" },
  region: { stroke: "#62c6b3", fill: "rgba(98, 198, 179, 0.14)", label: "REGION" },
  "reading-order": { stroke: "#a686e9", fill: "rgba(166, 134, 233, 0.12)", label: "ORDER" },
  heading: { stroke: "#f0b96f", fill: "rgba(240, 185, 111, 0.12)", label: "HEADING" },
  unclassified: { stroke: "#f58a8e", fill: "rgba(245, 138, 142, 0.12)", label: "UNCLASSIFIED" },
};

type OverlayLayerProps = {
  overlays: OverlayItem[];
  pageSize: PageSize;
  zoom: number;
  visibleKinds: Record<OverlayKind, boolean>;
  opacity: number;
  selectedOverlayId: string | null;
  onSelectOverlay: (overlay: OverlayItem) => void;
};

export function OverlayLayer({
  overlays,
  pageSize,
  zoom,
  visibleKinds,
  opacity,
  selectedOverlayId,
  onSelectOverlay,
}: OverlayLayerProps) {
  const visibleOverlays = useMemo(
    () => overlays.filter((overlay) => visibleKinds[overlay.kind]),
    [overlays, visibleKinds],
  );

  return (
    <svg
      className="absolute inset-0 h-full w-full"
      width={pageSize.width * zoom}
      height={pageSize.height * zoom}
      viewBox={`0 0 ${pageSize.width * zoom} ${pageSize.height * zoom}`}
      preserveAspectRatio="none"
      aria-label="Document overlays"
    >
      {visibleOverlays.map((overlay) => {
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

        return (
          <g key={overlay.id} onClick={() => onSelectOverlay(overlay)} style={{ cursor: "pointer" }}>
            <rect
              x={box.x0}
              y={box.y0}
              width={box.width}
              height={box.height}
              fill={style.fill}
              stroke={style.stroke}
              strokeWidth={isSelected ? 3 : 1.5}
              opacity={opacity}
              rx={3}
            />
            <rect
              x={box.x0}
              y={Math.max(0, box.y0 - 18)}
              width={Math.max(72, style.label.length * 8 + 18)}
              height={16}
              fill={style.stroke}
              opacity={0.9}
              rx={5}
            />
            <text x={box.x0 + 8} y={Math.max(12, box.y0 - 6)} fill="#09090b" fontSize="10" fontWeight="700">
              {style.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
