"use client";

import { useMemo } from "react";
import { OverlayLayer } from "@/components/overlay-layer";
import type { OverlayKind, OverlayItem, VisualizationDocument, VisualizationMode } from "@/lib/visualization-types";
import type { RenderedPage } from "@/hooks/usePdfViewer";

type PdfViewerProps = {
  document: VisualizationDocument;
  renderedPages: RenderedPage[];
  zoom: number;
  visibleKinds: Record<OverlayKind, boolean>;
  opacity: number;
  selectedOverlayId: string | null;
  onSelectOverlay: (overlay: OverlayItem) => void;
  onClearSelection: () => void;
  visualizationMode: VisualizationMode;
};

export function PdfViewer({
  document,
  renderedPages,
  zoom,
  visibleKinds,
  opacity,
  selectedOverlayId,
  onSelectOverlay,
  onClearSelection,
  visualizationMode,
}: PdfViewerProps) {
  const pageMap = useMemo(
    () => new Map(renderedPages.map((page) => [page.pageIndex, page])),
    [renderedPages]
  );

  return (
    <div
      className="space-y-4"
      onClick={onClearSelection}
    >
      {document.pages.map((page, pageIdx) => {
        const rendered = pageMap.get(page.pageIndex);
        const overlays = page.overlays;
        const width = rendered?.width ?? page.width * zoom;
        const height = rendered?.height ?? page.height * zoom;

        return (
          <div
            key={page.pageIndex}
            className="page-canvas-container animate-slide-up"
            style={{ animationDelay: `${pageIdx * 40}ms`, width }}
          >
            {/* Minimal page header strip */}
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                padding: "6px 10px",
                background: "var(--bg-surface)",
                borderBottom: "1px solid var(--border-subtle)",
                fontSize: "11px",
                color: "var(--text-muted)",
                letterSpacing: "0.04em",
              }}
            >
              <span style={{ fontFamily: "var(--font-mono)" }}>
                Page {page.pageIndex + 1}
              </span>
              <span style={{ fontFamily: "var(--font-mono)" }}>
                {Math.round(page.width)} × {Math.round(page.height)}
              </span>
              <span style={{ color: "var(--text-disabled)" }}>
                {overlays.length} overlays
              </span>
            </div>

            {/* Canvas area */}
            <div
              style={{
                position: "relative",
                width,
                height,
                background: "#fff",
              }}
            >
              {rendered ? (
                <img
                  src={rendered.dataUrl}
                  width={rendered.width}
                  height={rendered.height}
                  alt={`PDF page ${page.pageIndex + 1}`}
                  style={{
                    position: "absolute",
                    inset: 0,
                    width: "100%",
                    height: "100%",
                    objectFit: "fill",
                    display: "block",
                    userSelect: "none",
                  }}
                  draggable={false}
                />
              ) : (
                <div
                  style={{
                    position: "absolute",
                    inset: 0,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    background: "var(--bg-elevated)",
                    color: "var(--text-muted)",
                    fontSize: "13px",
                  }}
                >
                  Loading page {page.pageIndex + 1}…
                </div>
              )}

              <OverlayLayer
                overlays={overlays}
                pageSize={{ width: page.width, height: page.height }}
                zoom={zoom}
                visibleKinds={visibleKinds}
                opacity={opacity}
                selectedOverlayId={selectedOverlayId}
                onSelectOverlay={onSelectOverlay}
                visualizationMode={visualizationMode}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}
