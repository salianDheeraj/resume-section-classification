"use client";

import type { OverlayItem } from "@/lib/visualization-types";

type InspectorProps = {
  overlay: OverlayItem | null;
};

export function Inspector({ overlay }: InspectorProps) {
  return (
    <aside className="rounded-[1.8rem] border border-[var(--panel-border)] bg-[var(--panel-bg)] p-5 shadow-halo backdrop-blur-2xl xl:sticky xl:top-6">
      <div className="mb-4 flex items-start justify-between gap-3 border-b border-white/8 pb-4">
        <div className="space-y-2">
          <p className="text-[11px] uppercase tracking-[0.34em] text-[var(--accent-teal)]/85">Interactive inspector</p>
          <h2 className="text-2xl font-semibold text-white" style={{ fontFamily: "var(--font-display)" }}>
            Overlay dossier
          </h2>
          <p className="max-w-sm text-sm leading-6 text-white/55">
            A compact readout of the selected overlay, its geometry, and the reconstruction trace that produced it.
          </p>
        </div>
        <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-[11px] uppercase tracking-[0.22em] text-white/72">
          {overlay ? overlay.kind.toUpperCase() : "None selected"}
        </span>
      </div>
      {overlay ? (
        <div className="space-y-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <InspectorBadge label="Overlay ID" value={overlay.id} />
            <InspectorBadge label="Kind" value={overlay.kind} />
            <InspectorBadge label="Confidence" value={overlay.confidence != null ? overlay.confidence.toFixed(3) : "-"} />
            <InspectorBadge label="Inferred order" value={overlay.inferredOrder ?? "-"} />
          </div>
          {overlay.kind === "section" && overlay.metadata ? (
            <div className="space-y-3 rounded-[1.2rem] border border-[var(--accent-ink)]/30 bg-[var(--accent-ink)]/8 p-4">
              <div className="text-[11px] uppercase tracking-[0.26em] text-[var(--accent-ink)]/70">Section Metadata</div>
              <div className="grid grid-cols-2 gap-2 text-xs text-white/80">
                <InspectorRow label="Parent ID" value={(overlay.metadata?.parent_section_id as string) || "Root"} />
                <InspectorRow label="Group Index" value={String(overlay.metadata?.group_index ?? "-")} />
                <InspectorRow label="Children" value={String(overlay.metadata?.child_count ?? "0")} />
                <InspectorRow label="Regions" value={String(overlay.metadata?.region_count ?? "0")} />
                {(overlay.metadata?.boundary_reason_codes as string[])?.length > 0 && (
                  <InspectorRow label="Boundary Codes" value={(overlay.metadata.boundary_reason_codes as string[]).join(", ")} />
                )}
                {(overlay.metadata?.ownership_reason_codes as string[])?.length > 0 && (
                  <InspectorRow label="Ownership Codes" value={(overlay.metadata.ownership_reason_codes as string[]).join(", ")} />
                )}
              </div>
            </div>
          ) : null}
          <dl className="grid grid-cols-1 gap-3 text-sm text-white/80">
            <InspectorRow label="BBox" value={formatBox(overlay.bbox)} />
            <InspectorRow label="Raw BBox" value={overlay.rawBBox ? formatBox(overlay.rawBBox) : "-"} />
            <InspectorRow label="Normalized BBox" value={overlay.normalizedBBox ? formatBox(overlay.normalizedBBox) : "-"} />
            <InspectorRow label="Viewport BBox" value={overlay.viewportBBox ? formatBox(overlay.viewportBBox) : "-"} />
            <InspectorRow label="Page Size" value={formatSize(overlay.pageWidth, overlay.pageHeight)} />
            <InspectorRow label="Viewport Size" value={formatSize(overlay.viewportWidth, overlay.viewportHeight)} />
            <InspectorRow label="Source PDF" value={overlay.sourcePdfId ?? "-"} />
            <InspectorRow label="Region ID" value={overlay.regionId ?? "-"} />
            <InspectorRow label="Extraction Index" value={overlay.extractionIndex ?? "-"} />
            <InspectorRow label="Font Size" value={overlay.fontSize != null ? overlay.fontSize.toFixed(2) : "-"} />
            <InspectorRow label="Text Preview" value={overlay.textPreview ?? "-"} />
            <InspectorRow label="Trace Metadata" value={formatTrace(overlay.trace)} />
            <InspectorRow label="Validation" value={overlay.validationIssues?.length ? overlay.validationIssues.join(" | ") : "ok"} />
            <InspectorRow label="Transforms" value={formatTransforms(overlay.transformChain)} />
          </dl>
        </div>
      ) : (
        <p className="rounded-[1.2rem] border border-white/8 bg-white/4 p-4 text-sm leading-6 text-white/60">
          Click any overlay to inspect its coordinates, extraction metadata, inferred order, and trace information.
        </p>
      )}
    </aside>
  );
}

function InspectorRow({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-[1rem] border border-white/8 bg-white/4 px-3 py-3">
      <dt className="text-[10px] uppercase tracking-[0.24em] text-white/42">{label}</dt>
      <dd className="mt-1 break-all text-[13px] leading-6 text-white/92">{value}</dd>
    </div>
  );
}

function InspectorBadge({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-[1rem] border border-white/8 bg-white/4 px-3 py-3">
      <div className="text-[10px] uppercase tracking-[0.24em] text-white/40">{label}</div>
      <div className="mt-2 break-all text-sm text-white">{value}</div>
    </div>
  );
}

function formatBox(box: { x0: number; y0: number; x1: number; y1: number }) {
  return `(${box.x0.toFixed(1)}, ${box.y0.toFixed(1)}) → (${box.x1.toFixed(1)}, ${box.y1.toFixed(1)})`;
}

function formatSize(width?: number, height?: number) {
  if (width == null || height == null) return "-";
  return `${width.toFixed(1)} × ${height.toFixed(1)}`;
}

function formatTrace(trace: OverlayItem["trace"]) {
  if (!trace) return "-";
  return [trace.stage, trace.event, trace.traceId].filter(Boolean).join(" / ");
}

function formatTransforms(
  transforms: OverlayItem["transformChain"],
) {
  if (!transforms || transforms.length === 0) return "-";
  return transforms
    .map((step) => `${step.stage}: ${step.inputBBox.x0.toFixed(2)},${step.inputBBox.y0.toFixed(2)} → ${step.outputBBox.x0.toFixed(2)},${step.outputBBox.y0.toFixed(2)}`)
    .join(" | ");
}
