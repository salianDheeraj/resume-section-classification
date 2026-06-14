"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { Inspector } from "@/components/inspector";
import { PdfViewer } from "@/components/pdf-viewer";
import { KIND_CONFIG } from "@/components/overlay-layer";
import { usePdfViewer } from "@/hooks/usePdfViewer";
import { sampleDocument } from "@/lib/sample-data";
import type {
  OverlayKind,
  OverlayItem,
  VisualizationDocument,
  VisualizationMode,
} from "@/lib/visualization-types";

// ─── Types ────────────────────────────────────────────────────────────────────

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
  progress?: number;
  progress_message?: string | null;
  error?: string | null;
};

type BackendStatus =
  | { phase: "idle" }
  | { phase: "uploading" }
  | { phase: "processing"; message: string; progress?: number; progressMessage?: string | null }
  | { phase: "ready"; documentId: string }
  | { phase: "error"; message: string };

const OVERLAY_KINDS: OverlayKind[] = [
  "heading-feature",
  "raw",
  "region",
  "reading-order",
  "heading",
  "unclassified",
  "section",
  "entry-interior",
  "runtime-cluster",
  "alignment-cluster",
  "containment-valley",
  "penalty-crossing",
  "vector-divider",
  "containment-graphic",
  "graphic-penalty-crossing",
  "localized-x-valley",
];

const VISUALIZATION_MODES: { value: VisualizationMode; label: string }[] = [
  { value: "heading-features", label: "Heading Features" },
  { value: "semantic-sections", label: "Sections" },
  { value: "child-groups", label: "Groups" },
  { value: "raw-regions", label: "Raw Regions" },
  { value: "entry-structure", label: "Entry Structure" },
];

// ─── Component ────────────────────────────────────────────────────────────────

export function VisualizationShell() {
  const [file, setFile] = useState<File | null>(null);
  const [zoom, setZoom] = useState(1);
  const [opacity, setOpacity] = useState(0.85);
  const [documentId, setDocumentId] = useState<string | null>(null);
  const [geometryDocument, setGeometryDocument] = useState<VisualizationDocument | null>(null);
  const [visualizationMode, setVisualizationMode] = useState<VisualizationMode>("heading-features");
  const [visibleKinds, setVisibleKinds] = useState<Record<OverlayKind, boolean>>({
    "heading-feature": true,
    raw: true,
    region: true,
    "reading-order": true,
    heading: true,
    unclassified: true,
    section: true,
    "entry-interior": true,
    "runtime-cluster": true,
    "alignment-cluster": true,
    "containment-valley": true,
    "penalty-crossing": true,
    "vector-divider": true,
    "containment-graphic": true,
    "graphic-penalty-crossing": true,
    "localized-x-valley": true,
  });
  const [selectedOverlay, setSelectedOverlay] = useState<OverlayItem | null>(null);
  const [backendStatus, setBackendStatus] = useState<BackendStatus>({ phase: "idle" });
  const [inspectorOpen, setInspectorOpen] = useState(true);

  const { pages, loading, error } = usePdfViewer(file, zoom);

  // Load document ID from URL params
  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const idFromUrl = params.get("document_id") || params.get("documentId");
    if (idFromUrl) setDocumentId(idFromUrl);
  }, []);

  // Load geometry when document ID changes
  useEffect(() => {
    if (!documentId) return;
    let cancelled = false;

    async function loadGeometry() {
      try {
        const response = await fetch(`/api/debug/geometry/${documentId}?zoom=${zoom}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = (await response.json()) as VisualizationDocument;
        if (!cancelled) setGeometryDocument(data);
      } catch {
        if (!cancelled) setGeometryDocument(null);
      }
    }

    void loadGeometry();
    return () => { cancelled = true; };
  }, [documentId, zoom]);

  const document: VisualizationDocument = useMemo(() => {
    if (geometryDocument) return geometryDocument;
    if (pages.length === 0) return sampleDocument;
    return {
      documentId: sampleDocument.documentId,
      parserVersion: sampleDocument.parserVersion,
      pages: pages.map((page) => ({
        pageIndex: page.pageIndex,
        width: page.width,
        height: page.height,
        rotation: page.rotation,
        overlays:
          sampleDocument.pages.find((p) => p.pageIndex === page.pageIndex)?.overlays ?? [],
      })),
    };
  }, [geometryDocument, pages]);

  // File upload handler
  async function handleFileSelection(nextFile: File | null) {
    setFile(nextFile);
    setGeometryDocument(null);
    setDocumentId(null);
    setSelectedOverlay(null);

    if (!nextFile) {
      setBackendStatus({ phase: "idle" });
      return;
    }

    try {
      setBackendStatus({ phase: "uploading" });
      const formData = new FormData();
      formData.append("file", nextFile);

      const response = await fetch("/api/resume/upload", {
        method: "POST",
        body: formData,
      });
      if (!response.ok) throw new Error(await response.text() || "Upload failed");

      const data = (await response.json()) as UploadResponse;
      setBackendStatus({ phase: "processing", message: "Analyzing…" });

      for (let attempt = 0; attempt < 120; attempt += 1) {
        const statusResponse = await fetch(`/api/resume/status/${data.job_id}`);
        if (!statusResponse.ok) throw new Error("Status check failed");
        const statusData = (await statusResponse.json()) as JobStatusResponse;

        setBackendStatus({
          phase: "processing",
          message: statusData.message,
          progress: statusData.progress,
          progressMessage: statusData.progress_message,
        });

        if (statusData.status === "succeeded" && statusData.document_id) {
          setDocumentId(statusData.document_id);
          setBackendStatus({ phase: "ready", documentId: statusData.document_id });
          return;
        }
        if (statusData.status === "failed" || statusData.status === "cancelled") {
          throw new Error(statusData.error || statusData.message);
        }

        await new Promise((resolve) => setTimeout(resolve, 500));
      }
      throw new Error("Processing timed out");
    } catch (uploadError) {
      const message = uploadError instanceof Error ? uploadError.message : "Upload failed";
      setBackendStatus({ phase: "error", message });
    }
  }

  const toggleKind = useCallback((kind: OverlayKind) => {
    setVisibleKinds((prev) => ({ ...prev, [kind]: !prev[kind] }));
  }, []);

  const clearSelection = useCallback(() => setSelectedOverlay(null), []);

  const totalOverlays = useMemo(
    () => document.pages.reduce((sum, p) => sum + p.overlays.length, 0),
    [document]
  );

  const overlaysPerKind = useMemo(
    () =>
      OVERLAY_KINDS.reduce(
        (acc, k) => ({
          ...acc,
          [k]: document.pages.reduce(
            (sum, p) => sum + p.overlays.filter((o) => o.kind === k).length,
            0
          ),
        }),
        {} as Record<OverlayKind, number>
      ),
    [document]
  );

  const visibleCount = useMemo(() => {
    return document.pages.reduce((sum, p) => {
      return (
        sum +
        p.overlays.filter((o) => {
          if (!visibleKinds[o.kind]) return false;
          if (visualizationMode === "heading-features") return o.kind === "heading-feature";
          if (visualizationMode === "semantic-sections") return o.kind === "section" || o.kind === "containment-valley" || o.kind === "vector-divider" || o.kind === "containment-graphic" || o.kind === "graphic-penalty-crossing" || o.kind === "penalty-crossing";
          if (visualizationMode === "child-groups") return o.kind === "section" || o.kind === "region" || o.kind === "alignment-cluster" || o.kind === "vector-divider" || o.kind === "containment-graphic";
          if (visualizationMode === "raw-regions") return o.kind !== "section" && o.kind !== "runtime-cluster" && o.kind !== "graphic-penalty-crossing";
          if (visualizationMode === "entry-structure") return o.kind === "entry-interior" || o.kind === "section" || o.kind === "runtime-cluster" || o.kind === "penalty-crossing" || o.kind === "graphic-penalty-crossing" || o.kind === "vector-divider" || o.kind === "containment-graphic";
          return true;
        }).length
      );
    }, 0);
  }, [document, visibleKinds, visualizationMode]);

  return (
    <div id="workstation-root">
      {/* ── Toolbar ─────────────────────────────────────────── */}
      <Toolbar
        file={file}
        onFileChange={handleFileSelection}
        zoom={zoom}
        onZoomChange={setZoom}
        opacity={opacity}
        onOpacityChange={setOpacity}
        visualizationMode={visualizationMode}
        onModeChange={setVisualizationMode}
        backendStatus={backendStatus}
        visibleCount={visibleCount}
        totalOverlays={totalOverlays}
        inspectorOpen={inspectorOpen}
        onToggleInspector={() => setInspectorOpen((v) => !v)}
        loading={loading}
        error={error}
      />

      {/* ── Body: sidebar + canvas + inspector ──────────────── */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: inspectorOpen ? "200px 1fr 300px" : "200px 1fr",
          overflow: "hidden",
          minHeight: 0,
          height: "100%",
        }}
      >
        {/* Left sidebar: overlay filters */}
        <OverlayFilterSidebar
          visibleKinds={visibleKinds}
          onToggleKind={toggleKind}
          visualizationMode={visualizationMode}
          onModeChange={setVisualizationMode}
          overlaysPerKind={overlaysPerKind}
        />

        {/* Main document canvas */}
        <main
          style={{
            overflow: "auto",
            padding: "16px",
            background: "var(--bg-base)",
            minWidth: 0,
          }}
        >
          {loading && (
            <StatusBanner kind="info">Rendering PDF pages…</StatusBanner>
          )}
          {error && (
            <StatusBanner kind="error">{error}</StatusBanner>
          )}
          <PdfViewer
            document={document}
            renderedPages={pages}
            zoom={zoom}
            visibleKinds={visibleKinds}
            opacity={opacity}
            selectedOverlayId={selectedOverlay?.id ?? null}
            onSelectOverlay={setSelectedOverlay}
            onClearSelection={clearSelection}
            visualizationMode={visualizationMode}
          />
        </main>

        {/* Right inspector panel */}
        {inspectorOpen && <Inspector overlay={selectedOverlay} />}
      </div>
    </div>
  );
}

// ─── Toolbar ──────────────────────────────────────────────────────────────────

function Toolbar({
  file,
  onFileChange,
  zoom,
  onZoomChange,
  opacity,
  onOpacityChange,
  visualizationMode,
  onModeChange,
  backendStatus,
  visibleCount,
  totalOverlays,
  inspectorOpen,
  onToggleInspector,
  loading,
  error,
}: {
  file: File | null;
  onFileChange: (f: File | null) => void;
  zoom: number;
  onZoomChange: (z: number) => void;
  opacity: number;
  onOpacityChange: (o: number) => void;
  visualizationMode: VisualizationMode;
  onModeChange: (m: VisualizationMode) => void;
  backendStatus: BackendStatus;
  visibleCount: number;
  totalOverlays: number;
  inspectorOpen: boolean;
  onToggleInspector: () => void;
  loading: boolean;
  error: string | null;
}) {
  return (
    <div className="toolbar" role="toolbar" aria-label="Workstation controls">
      {/* App identity */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: "8px",
          marginRight: "4px",
          flexShrink: 0,
        }}
      >
        <svg
          width="18"
          height="18"
          viewBox="0 0 18 18"
          fill="none"
          aria-hidden
        >
          <rect x="1" y="1" width="7" height="7" rx="1.5" fill="var(--accent)" opacity="0.9" />
          <rect x="10" y="1" width="7" height="7" rx="1.5" fill="var(--accent)" opacity="0.5" />
          <rect x="1" y="10" width="7" height="7" rx="1.5" fill="var(--accent)" opacity="0.5" />
          <rect x="10" y="10" width="7" height="7" rx="1.5" fill="var(--accent)" opacity="0.3" />
        </svg>
        <span
          style={{
            fontSize: "13px",
            fontWeight: 600,
            color: "var(--text-primary)",
            letterSpacing: "-0.01em",
          }}
        >
          PDF Inspector
        </span>
      </div>

      <div className="toolbar-divider" />

      {/* File upload */}
      <label
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: "6px",
          padding: "5px 10px",
          borderRadius: "5px",
          fontSize: "12px",
          fontWeight: 500,
          cursor: "pointer",
          border: "1px solid",
          transition: "all 0.12s",
          flexShrink: 0,
          ...(file
            ? {
                background: "var(--accent-dim)",
                borderColor: "rgba(91,140,255,0.25)",
                color: "var(--accent-text)",
              }
            : {
                background: "var(--accent)",
                borderColor: "var(--accent)",
                color: "#fff",
              }),
        }}
        aria-label="Choose PDF file"
      >
        <svg width="13" height="13" viewBox="0 0 13 13" fill="none" aria-hidden>
          <path
            d="M2 10h9M6.5 2v6M4 5l2.5-3 2.5 3"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
        {file ? file.name.slice(0, 20) + (file.name.length > 20 ? "…" : "") : "Open PDF"}
        <input
          type="file"
          accept="application/pdf"
          style={{ display: "none" }}
          onChange={(e) => onFileChange(e.target.files?.[0] ?? null)}
        />
      </label>

      {/* Backend status */}
      <BackendStatusBadge status={backendStatus} loading={loading} error={error} />

      <div style={{ flex: 1 }} />

      {/* Mode selector */}
      <div style={{ display: "flex", alignItems: "center", gap: "2px" }}>
        {VISUALIZATION_MODES.map(({ value, label }) => (
          <button
            key={value}
            className={`btn ${visualizationMode === value ? "btn-secondary" : "btn-ghost"}`}
            onClick={() => onModeChange(value)}
            aria-pressed={visualizationMode === value}
            style={{ padding: "4px 8px", fontSize: "11px" }}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="toolbar-divider" />

      {/* Overlay count */}
      <span
        style={{
          fontSize: "11px",
          color: "var(--text-muted)",
          fontFamily: "var(--font-mono)",
          flexShrink: 0,
        }}
      >
        {visibleCount}/{totalOverlays}
      </span>

      <div className="toolbar-divider" />

      {/* Zoom control */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: "6px",
          flexShrink: 0,
        }}
      >
        <button
          className="btn btn-ghost"
          onClick={() => onZoomChange(Math.max(0.5, zoom - 0.1))}
          aria-label="Zoom out"
          style={{ padding: "4px 6px", fontSize: "14px", fontWeight: 400 }}
        >
          −
        </button>
        <span
          style={{
            fontSize: "11px",
            fontFamily: "var(--font-mono)",
            color: "var(--text-secondary)",
            minWidth: "36px",
            textAlign: "center",
          }}
        >
          {Math.round(zoom * 100)}%
        </span>
        <button
          className="btn btn-ghost"
          onClick={() => onZoomChange(Math.min(3, zoom + 0.1))}
          aria-label="Zoom in"
          style={{ padding: "4px 6px", fontSize: "14px", fontWeight: 400 }}
        >
          +
        </button>
      </div>

      <div className="toolbar-divider" />

      {/* Opacity control */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: "6px",
          flexShrink: 0,
        }}
      >
        <svg width="13" height="13" viewBox="0 0 13 13" fill="none" aria-hidden>
          <circle cx="6.5" cy="6.5" r="5" stroke="var(--text-muted)" strokeWidth="1.2" />
          <path d="M6.5 1.5a5 5 0 0 1 0 10V1.5z" fill="var(--text-muted)" />
        </svg>
        <input
          type="range"
          min="0.1"
          max="1"
          step="0.05"
          value={opacity}
          onChange={(e) => onOpacityChange(Number(e.target.value))}
          aria-label={`Overlay opacity: ${Math.round(opacity * 100)}%`}
          style={{ width: "72px", accentColor: "var(--accent)", cursor: "pointer" }}
        />
      </div>

      <div className="toolbar-divider" />

      {/* Inspector toggle */}
      <button
        className={`btn ${inspectorOpen ? "btn-secondary" : "btn-ghost"}`}
        onClick={onToggleInspector}
        aria-label={inspectorOpen ? "Hide inspector" : "Show inspector"}
        aria-pressed={inspectorOpen}
        style={{ padding: "4px 8px", fontSize: "11px" }}
        title="Toggle inspector panel"
      >
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden>
          <rect x="1" y="2" width="5" height="10" rx="1" stroke="currentColor" strokeWidth="1.3" />
          <rect x="8" y="2" width="5" height="10" rx="1" fill="currentColor" opacity="0.5" />
        </svg>
        Inspector
      </button>
    </div>
  );
}

// ─── Overlay Filter Sidebar ───────────────────────────────────────────────────

function OverlayFilterSidebar({
  visibleKinds,
  onToggleKind,
  overlaysPerKind,
}: {
  visibleKinds: Record<OverlayKind, boolean>;
  onToggleKind: (k: OverlayKind) => void;
  visualizationMode: VisualizationMode;
  onModeChange: (m: VisualizationMode) => void;
  overlaysPerKind: Record<OverlayKind, number>;
}) {
  return (
    <nav
      className="sidebar"
      aria-label="Overlay layer filters"
      role="navigation"
    >
      <div className="panel-section-header">Overlay Layers</div>

      <div style={{ padding: "4px 0" }}>
        {OVERLAY_KINDS.map((kind) => {
          const config = KIND_CONFIG[kind];
          const isActive = visibleKinds[kind];
          const count = overlaysPerKind[kind] ?? 0;

          return (
            <button
              key={kind}
              onClick={() => onToggleKind(kind)}
              aria-pressed={isActive}
              aria-label={`${isActive ? "Hide" : "Show"} ${config.label} overlays (${count})`}
              style={{
                display: "flex",
                alignItems: "center",
                width: "100%",
                padding: "6px 12px",
                gap: "8px",
                background: isActive ? `${config.stroke}12` : "transparent",
                border: "none",
                borderLeft: isActive ? `2px solid ${config.stroke}` : "2px solid transparent",
                cursor: "pointer",
                fontSize: "12px",
                color: isActive ? "var(--text-primary)" : "var(--text-muted)",
                textAlign: "left",
                transition: "all 0.1s",
                lineHeight: 1,
              }}
              onMouseEnter={(e) => {
                if (!isActive) {
                  (e.currentTarget as HTMLElement).style.background = "var(--bg-elevated)";
                  (e.currentTarget as HTMLElement).style.color = "var(--text-secondary)";
                }
              }}
              onMouseLeave={(e) => {
                if (!isActive) {
                  (e.currentTarget as HTMLElement).style.background = "transparent";
                  (e.currentTarget as HTMLElement).style.color = "var(--text-muted)";
                }
              }}
            >
              {/* Color dot */}
              <span
                style={{
                  width: "8px",
                  height: "8px",
                  borderRadius: "50%",
                  background: isActive ? config.stroke : "var(--border-default)",
                  flexShrink: 0,
                  transition: "background 0.1s",
                }}
              />

              {/* Label */}
              <span style={{ flex: 1, fontWeight: isActive ? 500 : 400 }}>
                {config.label}
              </span>

              {/* Count badge */}
              {count > 0 && (
                <span
                  style={{
                    fontSize: "10px",
                    fontFamily: "var(--font-mono)",
                    color: isActive ? config.stroke : "var(--text-disabled)",
                    padding: "1px 5px",
                    borderRadius: "3px",
                    background: isActive ? `${config.stroke}15` : "var(--bg-elevated)",
                    minWidth: "20px",
                    textAlign: "center",
                  }}
                >
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      <div
        style={{
          marginTop: "auto",
          padding: "8px 12px 12px",
          borderTop: "1px solid var(--border-subtle)",
        }}
      >
        <div style={{ fontSize: "10px", color: "var(--text-disabled)", lineHeight: 1.6 }}>
          <div>Click layer to toggle visibility</div>
          <div>Click overlay on canvas to inspect</div>
        </div>
      </div>
    </nav>
  );
}

// ─── Status components ────────────────────────────────────────────────────────

function BackendStatusBadge({
  status,
  loading,
  error,
}: {
  status: BackendStatus;
  loading: boolean;
  error: string | null;
}) {
  if (error) {
    return (
      <span
        style={{
          fontSize: "11px",
          color: "var(--danger)",
          background: "var(--danger-dim)",
          border: "1px solid rgba(239,68,68,0.25)",
          borderRadius: "4px",
          padding: "3px 8px",
          flexShrink: 0,
        }}
      >
        PDF error
      </span>
    );
  }

  if (loading) {
    return (
      <span
        style={{
          fontSize: "11px",
          color: "var(--accent-text)",
          background: "var(--accent-dim)",
          border: "1px solid rgba(91,140,255,0.25)",
          borderRadius: "4px",
          padding: "3px 8px",
          flexShrink: 0,
        }}
      >
        Rendering…
      </span>
    );
  }

  if (status.phase === "idle") return null;

  if (status.phase === "uploading") {
    return (
      <span
        style={{
          fontSize: "11px",
          color: "var(--warning)",
          background: "var(--warning-dim)",
          border: "1px solid rgba(245,158,11,0.25)",
          borderRadius: "4px",
          padding: "3px 8px",
          flexShrink: 0,
        }}
      >
        Uploading…
      </span>
    );
  }

  if (status.phase === "processing") {
    const progress = status.progress ?? 0;
    const progressMessage = status.progressMessage || status.message || "Processing…";
    return (
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: "4px",
          width: "250px",
          padding: "6px 10px",
          background: "var(--bg-elevated)",
          border: "1px solid var(--border-subtle)",
          borderRadius: "6px",
          flexShrink: 0,
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            fontSize: "10px",
            color: "var(--text-secondary)",
            lineHeight: 1.2,
          }}
        >
          <span style={{ textOverflow: "ellipsis", overflow: "hidden", whiteSpace: "nowrap", maxWidth: "190px" }} title={progressMessage}>
            {progressMessage}
          </span>
          <span style={{ fontFamily: "var(--font-mono)", fontWeight: "bold" }}>
            {Math.round(progress)}%
          </span>
        </div>
        <div
          style={{
            height: "4px",
            width: "100%",
            background: "var(--border-default)",
            borderRadius: "2px",
            overflow: "hidden",
          }}
        >
          <div
            style={{
              height: "100%",
              width: `${progress}%`,
              background: "linear-gradient(90deg, var(--accent-text) 0%, #a5b4fc 100%)",
              borderRadius: "2px",
              transition: "width 0.3s ease-out-in",
            }}
          />
        </div>
      </div>
    );
  }

  if (status.phase === "ready") {
    return (
      <span
        style={{
          fontSize: "11px",
          color: "var(--success)",
          background: "var(--success-dim)",
          border: "1px solid rgba(34,197,94,0.25)",
          borderRadius: "4px",
          padding: "3px 8px",
          flexShrink: 0,
          display: "flex",
          alignItems: "center",
          gap: "4px",
        }}
      >
        <span>✓</span> Ready
      </span>
    );
  }

  if (status.phase === "error") {
    return (
      <span
        style={{
          fontSize: "11px",
          color: "var(--danger)",
          background: "var(--danger-dim)",
          border: "1px solid rgba(239,68,68,0.25)",
          borderRadius: "4px",
          padding: "3px 8px",
          flexShrink: 0,
          maxWidth: "200px",
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
        }}
        title={status.message}
      >
        ⚠ {status.message}
      </span>
    );
  }

  return null;
}

function StatusBanner({ kind, children }: { kind: "info" | "error"; children: React.ReactNode }) {
  const colors =
    kind === "error"
      ? { color: "var(--danger)", bg: "var(--danger-dim)", border: "rgba(239,68,68,0.25)" }
      : { color: "var(--accent-text)", bg: "var(--accent-dim)", border: "rgba(91,140,255,0.25)" };

  return (
    <div
      style={{
        marginBottom: "12px",
        padding: "8px 12px",
        borderRadius: "5px",
        fontSize: "12px",
        color: colors.color,
        background: colors.bg,
        border: `1px solid ${colors.border}`,
      }}
    >
      {children}
    </div>
  );
}
