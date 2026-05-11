"use client";

import { useEffect, useMemo, useState } from "react";

import { Inspector } from "@/components/inspector";
import { PdfViewer } from "@/components/pdf-viewer";
import { usePdfViewer } from "@/hooks/usePdfViewer";
import { sampleDocument } from "@/lib/sample-data";
import type { OverlayKind, OverlayItem, VisualizationDocument, VisualizationMode } from "@/lib/visualization-types";

const overlayKinds: OverlayKind[] = ["raw", "region", "reading-order", "heading", "unclassified", "section"];

type SectionBand = {
  id: string;
  title: string;
  pageIndex: number;
  y0: number;
  y1: number;
};

type UploadResponse = {
  success: boolean;
  job_id: string;
  status: string;
  filename: string;
  message: string;
};

type JobStatusResponse = {
  success: boolean;
  job_id: string;
  status: "pending" | "running" | "succeeded" | "failed" | "cancelled";
  document_id?: string | null;
  message: string;
  error?: string | null;
};

export function VisualizationShell() {
  const [file, setFile] = useState<File | null>(null);
  const [zoom, setZoom] = useState(1);
  const [opacity, setOpacity] = useState(0.75);
  const [documentId, setDocumentId] = useState<string | null>(null);
  const [geometryDocument, setGeometryDocument] = useState<VisualizationDocument | null>(null);
  const [visualizationMode, setVisualizationMode] = useState<VisualizationMode>("semantic-sections");
  const [visibleKinds, setVisibleKinds] = useState<Record<OverlayKind, boolean>>({
    raw: true,
    region: true,
    "reading-order": true,
    heading: true,
    unclassified: true,
    section: true,
  });
  const [selectedOverlay, setSelectedOverlay] = useState<OverlayItem | null>(null);
  const [backendStatus, setBackendStatus] = useState<string>("Idle");
  const [backendDocumentId, setBackendDocumentId] = useState<string | null>(null);
  const compareToIds = useMemo(() => {
    if (typeof window === "undefined") {
      return [] as string[];
    }

    return new URLSearchParams(window.location.search).getAll("compare_to");
  }, []);

  // Allow setting an existing document id via URL param for quick testing.
  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const idFromUrl = params.get("document_id") || params.get("documentId");
    if (idFromUrl) {
      setDocumentId(idFromUrl);
    }
  }, []);

  const { pages, loading, error } = usePdfViewer(file, zoom);

  useEffect(() => {
    if (!documentId) {
      return;
    }

    let cancelled = false;

    async function loadGeometry() {
      try {
        const compareQuery = compareToIds.map((id) => `compare_to=${encodeURIComponent(id)}`).join("&");
        const response = await fetch(
          `/api/debug/geometry/${documentId}?zoom=${zoom}${compareQuery ? `&${compareQuery}` : ""}`,
        );
        if (!response.ok) {
          throw new Error(`Failed to load geometry: ${response.statusText}`);
        }

        const data = (await response.json()) as VisualizationDocument;
        if (!cancelled) {
          setGeometryDocument(data);
        }
      } catch {
        if (!cancelled) {
          setGeometryDocument(null);
        }
      }
    }

    void loadGeometry();

    return () => {
      cancelled = true;
    };
  }, [compareToIds, documentId, zoom]);

  const document: VisualizationDocument = useMemo(() => {
    if (geometryDocument) {
      return geometryDocument;
    }

    if (pages.length === 0) {
      return sampleDocument;
    }

    return {
      documentId: sampleDocument.documentId,
      parserVersion: sampleDocument.parserVersion,
      pages: pages.map((page) => ({
        pageIndex: page.pageIndex,
        width: page.width,
        height: page.height,
        rotation: page.rotation,
        overlays: sampleDocument.pages.find((candidate) => candidate.pageIndex === page.pageIndex)?.overlays ?? [],
      })),
    };
  }, [geometryDocument, pages]);

  const sectionBands = useMemo(() => {
    return document.pages.flatMap((page) => {
      const headingOverlays = page.overlays
        .filter((overlay) => overlay.kind === "heading")
        .sort((left, right) => left.bbox.y0 - right.bbox.y0);

      return headingOverlays.map((heading, index) => {
        const nextHeading = headingOverlays[index + 1];
        const title = heading.label?.trim() || `Section ${index + 1}`;
        return {
          id: `${page.pageIndex}-${heading.id}`,
          title,
          pageIndex: page.pageIndex,
          y0: heading.bbox.y0,
          y1: nextHeading?.bbox.y0 ?? page.height,
        } satisfies SectionBand;
      });
    });
  }, [document.pages]);

  async function handleFileSelection(nextFile: File | null) {
    setFile(nextFile);
    setGeometryDocument(null);
    setDocumentId(null);
    setBackendDocumentId(null);

    if (!nextFile) {
      setBackendStatus("Idle");
      return;
    }

    try {
      setBackendStatus("Uploading to backend...");
      const formData = new FormData();
      formData.append("file", nextFile);

      const response = await fetch("/api/resume/upload", {
        method: "POST",
        body: formData,
      });
      if (!response.ok) {
        const message = await response.text();
        throw new Error(message || "Backend upload failed");
      }

      const data = (await response.json()) as UploadResponse;
      setBackendStatus("Processing in backend...");

      for (let attempt = 0; attempt < 120; attempt += 1) {
        const statusResponse = await fetch(`/api/resume/status/${data.job_id}`);
        if (!statusResponse.ok) {
          throw new Error(`Backend status failed: ${statusResponse.statusText}`);
        }
        const statusData = (await statusResponse.json()) as JobStatusResponse;
        setBackendStatus(statusData.message);

        if (statusData.status === "succeeded" && statusData.document_id) {
          setBackendDocumentId(statusData.document_id);
          setDocumentId(statusData.document_id);
          setBackendStatus("Processed and geometry loaded");
          return;
        }

        if (statusData.status === "failed" || statusData.status === "cancelled") {
          throw new Error(statusData.error || statusData.message);
        }

        await new Promise((resolve) => setTimeout(resolve, 500));
      }

      throw new Error("Backend processing timed out");
    } catch (uploadError) {
      const message = uploadError instanceof Error ? uploadError.message : "Backend upload failed";
      setBackendStatus(`Failed: ${message}`);
    }
  }

  return (
    <main className="relative mx-auto flex min-h-screen max-w-[1680px] flex-col gap-6 px-4 py-4 sm:px-6 lg:px-8 xl:px-10">
      <header className="overflow-hidden rounded-[2rem] border border-[var(--panel-border)] bg-[var(--panel-bg)] shadow-halo backdrop-blur-2xl">
        <div className="grid gap-6 p-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(360px,0.65fr)] xl:p-7">
          <div className="relative flex flex-col justify-between gap-6">
            <div className="space-y-4">
              <p className="text-[11px] uppercase tracking-[0.38em] text-[var(--accent-ink)]/90">Resume Structure Reconstruction</p>
              <div className="max-w-4xl space-y-4">
                <h1 className="max-w-3xl text-4xl font-semibold leading-[0.95] text-[#fff8ef] md:text-5xl lg:text-6xl" style={{ fontFamily: "var(--font-display)" }}>
                  Resume Atlas for forensic overlay inspection.
                </h1>
                <p className="max-w-3xl text-sm leading-7 text-white/68 md:text-base">
                  Load a document, compare reconstruction passes, and read the page like a layered dossier instead of a flat canvas.
                </p>
              </div>
            </div>

            <div className="grid gap-3 md:grid-cols-3">
              <Metric label="Document state" value={loading ? "Rendering pages" : file ? file.name : "Awaiting source PDF"} />
              <Metric label="Overlay mode" value="Reading-order, region, heading, and raw geometry" />
              <Metric label="Backend" value={backendStatus} />
            </div>
          </div>

          <div className="grid gap-3 self-stretch rounded-[1.6rem] border border-white/8 bg-black/20 p-4">
            <div className="grid grid-cols-2 gap-3 text-sm">
              <StatCard label="Pages" value={`${document.pages.length}`} />
              <StatCard label="Zoom" value={`${zoom.toFixed(2)}x`} />
              <StatCard label="Opacity" value={`${Math.round(opacity * 100)}%`} />
              <StatCard label="Selection" value={selectedOverlay ? selectedOverlay.kind : "none"} />
            </div>
            <div className="rounded-2xl border border-white/8 bg-white/5 p-4 text-sm text-white/72">
              <div className="text-[11px] uppercase tracking-[0.34em] text-white/38">Current source</div>
              <div className="mt-2 text-base text-white">{file ? file.name : "Choose a PDF file to begin"}</div>
              <div className="mt-2 text-xs leading-6 text-white/52">
                {error ? `PDF.js error: ${error}` : backendDocumentId ? `Backend document ${backendDocumentId}` : "No file has been uploaded yet."}
              </div>
            </div>
          </div>
        </div>

        <div className="border-t border-white/8 bg-black/10 px-6 py-5 xl:px-7">
          <div className="grid gap-4 xl:grid-cols-[minmax(0,1.3fr)_repeat(3,minmax(0,1fr))]">
            <label className="group flex cursor-pointer flex-col justify-between gap-2 rounded-[1.3rem] border border-dashed border-white/16 bg-white/5 px-4 py-4 transition hover:border-[var(--accent-teal)]/60 hover:bg-white/8">
              <span className="text-[11px] uppercase tracking-[0.3em] text-white/42">PDF source</span>
              <span className="text-base text-white/88 transition group-hover:text-white">{file ? file.name : "Choose a PDF file"}</span>
              <span className="text-xs leading-5 text-white/44">The upload pipeline renders pages, normalizes overlays, and fetches the geometry view.</span>
              <input
                type="file"
                accept="application/pdf"
                className="hidden"
                onChange={(event) => {
                  void handleFileSelection(event.target.files?.[0] ?? null);
                }}
              />
            </label>

            <ControlBlock label={`Zoom ${zoom.toFixed(2)}x`}>
              <input
                type="range"
                min="0.5"
                max="2.5"
                step="0.05"
                value={zoom}
                onChange={(event) => setZoom(Number(event.target.value))}
                className="w-full accent-[var(--accent-ink)]"
              />
            </ControlBlock>

            <ControlBlock label={`Opacity ${Math.round(opacity * 100)}%`}>
              <input
                type="range"
                min="0.15"
                max="1"
                step="0.05"
                value={opacity}
                onChange={(event) => setOpacity(Number(event.target.value))}
                className="w-full accent-[var(--accent-teal)]"
              />
            </ControlBlock>

            <ControlBlock label="Overlay sets">
              <div className="flex flex-wrap gap-2">
                {overlayKinds.map((kind) => (
                  <button
                    key={kind}
                    type="button"
                    className={`rounded-full border px-3 py-1.5 text-[11px] uppercase tracking-[0.22em] transition ${
                      visibleKinds[kind]
                        ? "border-[var(--accent-ink)]/55 bg-[var(--accent-ink)]/14 text-[#fff5e9]"
                        : "border-white/10 bg-white/5 text-white/46"
                    }`}
                    onClick={() => setVisibleKinds((current) => ({ ...current, [kind]: !current[kind] }))}
                  >
                    {kind}
                  </button>
                ))}
              </div>
            </ControlBlock>

            <ControlBlock label="Visualization mode">
              <div className="flex flex-wrap gap-2">
                {(["semantic-sections", "child-groups", "raw-regions"] as const).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    className={`rounded-full border px-3 py-1.5 text-[11px] uppercase tracking-[0.22em] transition ${
                      visualizationMode === mode
                        ? "border-[var(--accent-ink)]/55 bg-[var(--accent-ink)]/14 text-[#fff5e9]"
                        : "border-white/10 bg-white/5 text-white/46"
                    }`}
                    onClick={() => setVisualizationMode(mode)}
                  >
                    {mode.replace(/-/g, " ")}
                  </button>
                ))}
              </div>
            </ControlBlock>
          </div>
        </div>
      </header>

      <section className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_390px]">
        <div className="space-y-6">
          <div className="overflow-hidden rounded-[1.7rem] border border-[var(--panel-border)] bg-[var(--panel-bg)] p-4 shadow-halo backdrop-blur-xl">
            <div className="grid gap-3 md:grid-cols-3">
              <Metric label="Zoom sync" value="Canvas and overlays scale together" />
              <Metric label="Resize sync" value="Pages recompute with viewport size" />
              <Metric label="Debug mode" value="Click an overlay to inspect metadata" />
            </div>
          </div>

          {document.comparisons && document.comparisons.length > 0 ? (
            <div className="rounded-[1.7rem] border border-[var(--panel-border)] bg-[var(--panel-bg)] p-5 shadow-halo backdrop-blur-xl">
              <div className="mb-3 text-[11px] uppercase tracking-[0.32em] text-white/42">Comparison mode</div>
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                {document.comparisons.map((comparison: any) => (
                  <div key={comparison.documentId} className="rounded-[1.2rem] border border-white/8 bg-white/4 p-4 text-sm text-white/72">
                    <div className="font-medium text-white">{comparison.documentId}</div>
                    <div className="mt-2 text-xs leading-6 text-white/55">
                      <div>Pages: {comparison.pageCount}</div>
                      <div>Avg bbox width: {comparison.metrics?.avgBBoxWidth?.toFixed?.(2) ?? "-"}</div>
                      <div>Avg bbox height: {comparison.metrics?.avgBBoxHeight?.toFixed?.(2) ?? "-"}</div>
                      <div>
                        Spread:{" "}
                        {comparison.metrics?.coordinateSpread
                          ? `${comparison.metrics.coordinateSpread.x?.toFixed?.(1) ?? "-"} × ${comparison.metrics.coordinateSpread.y?.toFixed?.(1) ?? "-"}`
                          : "-"}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          <PdfViewer
            document={document}
            renderedPages={pages}
            zoom={zoom}
            visibleKinds={visibleKinds}
            opacity={opacity}
            selectedOverlayId={selectedOverlay?.id ?? null}
            onSelectOverlay={setSelectedOverlay}
            sectionBands={sectionBands}
            visualizationMode={visualizationMode}
          />
        </div>

        <div className="xl:sticky xl:top-6 xl:self-start">
          <Inspector overlay={selectedOverlay} />
        </div>
      </section>
    </main>
  );
}

function Badge({ label }: { label: string }) {
  return <div className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-white/78">{label}</div>;
}

function ControlBlock({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="rounded-[1.3rem] border border-white/10 bg-white/5 px-4 py-4">
      <div className="mb-3 text-[11px] uppercase tracking-[0.28em] text-white/40">{label}</div>
      {children}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-[1.2rem] border border-white/10 bg-white/5 px-4 py-3">
      <div className="text-[11px] uppercase tracking-[0.26em] text-white/40">{label}</div>
      <div className="mt-2 text-sm leading-6 text-white/78">{value}</div>
    </div>
  );
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-[1.2rem] border border-white/8 bg-white/4 px-4 py-3">
      <div className="text-[11px] uppercase tracking-[0.28em] text-white/38">{label}</div>
      <div className="mt-2 text-lg text-[#fff7ec]" style={{ fontFamily: "var(--font-display)" }}>
        {value}
      </div>
    </div>
  );
}
