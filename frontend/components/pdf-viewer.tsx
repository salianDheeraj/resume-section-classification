"use client";

import { useMemo } from "react";

import { OverlayLayer } from "@/components/overlay-layer";
import type { OverlayKind, OverlayItem, VisualizationDocument, VisualizationMode } from "@/lib/visualization-types";
import type { RenderedPage } from "@/hooks/usePdfViewer";

type SectionBand = {
  id: string;
  title: string;
  pageIndex: number;
  y0: number;
  y1: number;
};

type PdfViewerProps = {
  document: VisualizationDocument;
  renderedPages: RenderedPage[];
  zoom: number;
  visibleKinds: Record<OverlayKind, boolean>;
  opacity: number;
  selectedOverlayId: string | null;
  onSelectOverlay: (overlay: OverlayItem) => void;
  sectionBands: SectionBand[];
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
  sectionBands,
  visualizationMode,
}: PdfViewerProps) {
  const pageMap = useMemo(() => new Map(renderedPages.map((page) => [page.pageIndex, page])), [renderedPages]);

  return (
    <div className="space-y-7">
      {document.pages.map((page) => {
        const rendered = pageMap.get(page.pageIndex);
        const overlays = page.overlays;
        const pageBands = sectionBands.filter((band) => band.pageIndex === page.pageIndex);
        const width = rendered?.width ?? page.width * zoom;
        const height = rendered?.height ?? page.height * zoom;

        return (
          <section
            key={page.pageIndex}
            className="overflow-hidden rounded-[1.9rem] border border-[var(--panel-border)] bg-[rgba(255,255,255,0.03)] shadow-halo animate-fadeUp"
            style={{ animationDelay: `${page.pageIndex * 60}ms` }}
          >
            <div className="flex items-center justify-between border-b border-white/8 px-4 py-4 sm:px-5">
              <div>
                <p className="text-[11px] uppercase tracking-[0.3em] text-[var(--accent-ink)]/85">Page {page.pageIndex + 1}</p>
                <p className="mt-1 text-sm text-white/68">
                  {Math.round(page.width)} × {Math.round(page.height)} px
                </p>
              </div>
              <div className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-[11px] uppercase tracking-[0.2em] text-white/60">
                {overlays.length} overlays
              </div>
            </div>

            <div
              className="relative bg-[radial-gradient(circle_at_top_left,rgba(255,255,255,0.06),transparent_28%),linear-gradient(180deg,rgba(255,255,255,0.03),rgba(255,255,255,0.01))]"
              style={{ width, height }}
            >
              {pageBands.map((band, index) => {
                const top = band.y0 * zoom;
                const bandHeight = Math.max(0, (band.y1 - band.y0) * zoom);
                const palette = ["rgba(98,198,179,0.08)", "rgba(196,149,96,0.08)", "rgba(166,134,233,0.08)", "rgba(235,127,100,0.08)"];
                const borderPalette = ["rgba(98,198,179,0.38)", "rgba(196,149,96,0.38)", "rgba(166,134,233,0.38)", "rgba(235,127,100,0.38)"];
                const colorIndex = index % palette.length;

                return (
                  <div
                    key={band.id}
                    className="pointer-events-none absolute left-0 right-0"
                    style={{
                      top,
                      height: bandHeight,
                      background: palette[colorIndex],
                      borderTop: `1px solid ${borderPalette[colorIndex]}`,
                      borderBottom: `1px solid ${borderPalette[colorIndex]}`,
                    }}
                  >
                    <div
                      className="absolute left-3 top-2 rounded-full border px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.24em] text-white shadow-sm backdrop-blur-sm"
                      style={{
                        borderColor: borderPalette[colorIndex],
                        background: "rgba(12, 14, 18, 0.72)",
                      }}
                    >
                      {band.title}
                    </div>
                  </div>
                );
              })}
              {rendered ? (
                <img
                  src={rendered.dataUrl}
                  width={rendered.width}
                  height={rendered.height}
                  alt={`Rendered PDF page ${page.pageIndex + 1}`}
                  className="absolute inset-0 h-full w-full select-none object-fill"
                  draggable={false}
                />
              ) : (
                <div className="absolute inset-0 grid place-items-center text-sm text-white/50">Loading PDF...</div>
              )}
              <OverlayLayer
                overlays={overlays}
                pageSize={{ width, height }}
                zoom={1}
                visibleKinds={visibleKinds}
                opacity={opacity}
                selectedOverlayId={selectedOverlayId}
                onSelectOverlay={onSelectOverlay}
                visualizationMode={visualizationMode}
              />
            </div>
          </section>
        );
      })}
    </div>
  );
}
