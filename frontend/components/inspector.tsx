"use client";

import type { OverlayItem } from "@/lib/visualization-types";
import { KIND_CONFIG } from "@/components/overlay-layer";

type InspectorProps = {
  overlay: OverlayItem | null;
};

export function Inspector({ overlay }: InspectorProps) {
  if (!overlay) {
    return (
      <div className="inspector-panel">
        <div className="panel-section-header">Inspector</div>
        <div
          style={{
            padding: "24px 16px",
            color: "var(--text-muted)",
            fontSize: "13px",
            lineHeight: 1.6,
            textAlign: "center",
          }}
        >
          <div style={{ fontSize: "24px", marginBottom: "8px", opacity: 0.4 }}>⊡</div>
          <div style={{ color: "var(--text-secondary)", marginBottom: "4px" }}>No overlay selected</div>
          <div style={{ fontSize: "12px" }}>Click any overlay in the document to inspect its metadata</div>
        </div>
      </div>
    );
  }

  const config = KIND_CONFIG[overlay.kind];
  const labelText = overlay.label ?? config.label;

  return (
    <div className="inspector-panel">
      {/* Header */}
      <div
        style={{
          padding: "10px 12px",
          borderBottom: "1px solid var(--border-default)",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "8px",
          position: "sticky",
          top: 0,
          background: "var(--bg-surface)",
          zIndex: 2,
        }}
      >
        <div style={{ minWidth: 0 }}>
          <div
            style={{
              fontSize: "12px",
              fontWeight: 600,
              color: "var(--text-primary)",
              overflow: "hidden",
              textOverflow: "ellipsis",
              whiteSpace: "nowrap",
            }}
          >
            {labelText}
          </div>
          <div style={{ fontSize: "11px", color: "var(--text-muted)", marginTop: "1px" }}>
            {overlay.id}
          </div>
        </div>
        <span
          className="kind-badge"
          style={{
            background: `${config.stroke}18`,
            color: config.stroke,
            border: `1px solid ${config.stroke}35`,
            flexShrink: 0,
          }}
        >
          {config.label}
        </span>
      </div>

      {/* Core properties */}
      <InspectorSection label="Overview">
        <table className="property-table">
          <tbody>
            {overlay.confidence != null && (
              <PropertyRow label="Confidence">
                <ConfidenceValue value={overlay.confidence} />
              </PropertyRow>
            )}
            {overlay.inferredOrder != null && (
              <PropertyRow label="Read Order">
                <MonoValue>{overlay.inferredOrder}</MonoValue>
              </PropertyRow>
            )}
            {overlay.extractionIndex != null && (
              <PropertyRow label="Extraction #">
                <MonoValue>{overlay.extractionIndex}</MonoValue>
              </PropertyRow>
            )}
            {overlay.fontSize != null && (
              <PropertyRow label="Font Size">
                <MonoValue>{overlay.fontSize.toFixed(1)}pt</MonoValue>
              </PropertyRow>
            )}
            {overlay.regionId && (
              <PropertyRow label="Region ID">
                <MonoValue>{overlay.regionId}</MonoValue>
              </PropertyRow>
            )}
            {overlay.sourcePdfId && (
              <PropertyRow label="Source PDF">
                <MonoValue>{overlay.sourcePdfId}</MonoValue>
              </PropertyRow>
            )}
          </tbody>
        </table>
      </InspectorSection>

      {/* Text content */}
      {overlay.textPreview && (
        <InspectorSection label="Content Preview">
          <div
            style={{
              padding: "8px 12px",
              fontSize: "12px",
              color: "var(--text-primary)",
              lineHeight: 1.6,
              fontStyle: "italic",
              borderLeft: `2px solid ${config.stroke}`,
              margin: "4px 12px",
              background: "var(--bg-elevated)",
              borderRadius: "0 3px 3px 0",
            }}
          >
            {overlay.textPreview}
          </div>
        </InspectorSection>
      )}

      {/* Geometry */}
      <InspectorSection label="Geometry">
        <table className="property-table">
          <tbody>
            <PropertyRow label="BBox">
              <MonoValue>{formatBox(overlay.bbox)}</MonoValue>
            </PropertyRow>
            {overlay.rawBBox && (
              <PropertyRow label="Raw BBox">
                <MonoValue>{formatBox(overlay.rawBBox)}</MonoValue>
              </PropertyRow>
            )}
            {overlay.normalizedBBox && (
              <PropertyRow label="Normalized">
                <MonoValue>{formatBoxNorm(overlay.normalizedBBox)}</MonoValue>
              </PropertyRow>
            )}
            {overlay.viewportBBox && (
              <PropertyRow label="Viewport">
                <MonoValue>{formatBox(overlay.viewportBBox)}</MonoValue>
              </PropertyRow>
            )}
            {overlay.pageWidth != null && overlay.pageHeight != null && (
              <PropertyRow label="Page Size">
                <MonoValue>
                  {Math.round(overlay.pageWidth)} × {Math.round(overlay.pageHeight)}
                </MonoValue>
              </PropertyRow>
            )}
          </tbody>
        </table>
      </InspectorSection>

      {/* Section-specific metadata */}
      {overlay.kind === "section" && overlay.metadata && (
        <InspectorSection label="Section Structure">
          <table className="property-table">
            <tbody>
              {overlay.metadata.parent_section_id != null && (
                <PropertyRow label="Parent">
                  <MonoValue>{String(overlay.metadata.parent_section_id) || "Root"}</MonoValue>
                </PropertyRow>
              )}
              {overlay.metadata.group_index != null && (
                <PropertyRow label="Group">
                  <MonoValue>{String(overlay.metadata.group_index)}</MonoValue>
                </PropertyRow>
              )}
              {overlay.metadata.child_count != null && (
                <PropertyRow label="Children">
                  <MonoValue>{String(overlay.metadata.child_count)}</MonoValue>
                </PropertyRow>
              )}
              {overlay.metadata.region_count != null && (
                <PropertyRow label="Regions">
                  <MonoValue>{String(overlay.metadata.region_count)}</MonoValue>
                </PropertyRow>
              )}
              {Array.isArray(overlay.metadata.boundary_reason_codes) &&
                (overlay.metadata.boundary_reason_codes as string[]).length > 0 && (
                  <PropertyRow label="Boundary">
                    <MonoValue>
                      {(overlay.metadata.boundary_reason_codes as string[]).join(", ")}
                    </MonoValue>
                  </PropertyRow>
                )}
            </tbody>
          </table>
        </InspectorSection>
      )}

      {/* Entry Interior metadata */}
      {overlay.kind === "entry-interior" && overlay.metadata && (
        <InspectorSection label="Entry Coherence">
          <table className="property-table">
            <tbody>
              {overlay.metadata.entry_id != null && (
                <PropertyRow label="Entry ID">
                  <MonoValue>{String(overlay.metadata.entry_id)}</MonoValue>
                </PropertyRow>
              )}
              {overlay.metadata.coherence_score != null && (
                <PropertyRow label="Coherence">
                  <ConfidenceValue value={Number(overlay.metadata.coherence_score)} />
                </PropertyRow>
              )}
              {!!overlay.metadata.coherence_signals &&
                typeof overlay.metadata.coherence_signals === "object" && (
                  Object.entries(overlay.metadata.coherence_signals as Record<string, number>).map(
                    ([key, val]) => (
                      <PropertyRow key={key} label={key.replace(/_/g, " ")}>
                        <ConfidenceValue value={val} />
                      </PropertyRow>
                    )
                  )
                )}
            </tbody>
          </table>
        </InspectorSection>
      )}

      {overlay.kind === "heading-feature" && overlay.metadata && (
        <InspectorSection label="Observed Heading Features">
          <table className="property-table">
            <tbody>
              {Object.entries(overlay.metadata)
                .filter(([key]) => !["document_id", "source_path", "block_id", "page_index", "block_index", "text"].includes(key))
                .map(([key, value]) => (
                  <PropertyRow key={key} label={key.replace(/_/g, " ")}>
                    <MonoValue>{formatMetadataValue(value)}</MonoValue>
                  </PropertyRow>
                ))}
            </tbody>
          </table>
        </InspectorSection>
      )}

      {/* Trace */}
      {overlay.trace && (
        <InspectorSection label="Trace">
          <table className="property-table">
            <tbody>
              {overlay.trace.stage && (
                <PropertyRow label="Stage">
                  <MonoValue>{overlay.trace.stage}</MonoValue>
                </PropertyRow>
              )}
              {overlay.trace.event && (
                <PropertyRow label="Event">
                  <MonoValue>{overlay.trace.event}</MonoValue>
                </PropertyRow>
              )}
              {overlay.trace.traceId && (
                <PropertyRow label="Trace ID">
                  <MonoValue>{overlay.trace.traceId}</MonoValue>
                </PropertyRow>
              )}
            </tbody>
          </table>
        </InspectorSection>
      )}

      {/* Validation */}
      {overlay.validationIssues && overlay.validationIssues.length > 0 ? (
        <InspectorSection label="Validation Issues">
          <div style={{ padding: "4px 12px 8px" }}>
            {overlay.validationIssues.map((issue, i) => (
              <div
                key={i}
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: "6px",
                  padding: "4px 0",
                  fontSize: "11px",
                  color: "var(--danger)",
                  borderBottom: i < overlay.validationIssues!.length - 1 ? "1px solid var(--border-subtle)" : "none",
                }}
              >
                <span style={{ opacity: 0.7, flexShrink: 0 }}>⚠</span>
                <span style={{ fontFamily: "var(--font-mono)", lineHeight: 1.4 }}>{issue}</span>
              </div>
            ))}
          </div>
        </InspectorSection>
      ) : (
        <InspectorSection label="Validation">
          <div
            style={{
              padding: "6px 12px",
              fontSize: "11px",
              color: "var(--success)",
              display: "flex",
              alignItems: "center",
              gap: "5px",
            }}
          >
            <span>✓</span>
            <span>No issues detected</span>
          </div>
        </InspectorSection>
      )}

      {/* Transform chain (collapsible) */}
      {overlay.transformChain && overlay.transformChain.length > 0 && (
        <details style={{ borderTop: "1px solid var(--border-subtle)" }}>
          <summary
            style={{
              padding: "8px 12px",
              fontSize: "10px",
              fontWeight: 600,
              letterSpacing: "0.08em",
              textTransform: "uppercase",
              color: "var(--text-muted)",
              cursor: "pointer",
              userSelect: "none",
              display: "flex",
              alignItems: "center",
              gap: "6px",
            }}
          >
            <span style={{ fontSize: "9px" }}>▶</span>
            Transform Chain
          </summary>
          <div style={{ padding: "4px 0 8px" }}>
            {overlay.transformChain.map((step, i) => (
              <div
                key={i}
                style={{
                  padding: "4px 12px",
                  fontSize: "11px",
                  fontFamily: "var(--font-mono)",
                  color: "var(--text-secondary)",
                  borderBottom:
                    i < overlay.transformChain!.length - 1
                      ? "1px solid var(--border-subtle)"
                      : "none",
                }}
              >
                <span style={{ color: "var(--text-muted)" }}>{step.stage}</span>
                <span style={{ margin: "0 6px", color: "var(--border-strong)" }}>→</span>
                <span>
                  ({step.outputBBox.x0.toFixed(1)}, {step.outputBBox.y0.toFixed(1)})
                </span>
              </div>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}

// ─── Sub-components ───────────────────────────────────────────────────────────

function InspectorSection({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div style={{ borderTop: "1px solid var(--border-subtle)" }}>
      <div className="panel-section-header">{label}</div>
      {children}
    </div>
  );
}

function PropertyRow({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <tr>
      <td>{label}</td>
      <td>{children}</td>
    </tr>
  );
}

function MonoValue({ children }: { children: React.ReactNode }) {
  return (
    <span
      style={{
        fontFamily: "var(--font-mono), monospace",
        fontSize: "11.5px",
        color: "var(--text-primary)",
      }}
    >
      {children}
    </span>
  );
}

function ConfidenceValue({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const color =
    value >= 0.8 ? "var(--success)" : value >= 0.5 ? "var(--warning)" : "var(--danger)";
  return (
    <span
      style={{
        fontFamily: "var(--font-mono), monospace",
        fontSize: "11.5px",
        color,
      }}
    >
      {pct}%
    </span>
  );
}

function formatBox(box: { x0: number; y0: number; x1: number; y1: number }) {
  return `(${box.x0.toFixed(0)}, ${box.y0.toFixed(0)}) → (${box.x1.toFixed(0)}, ${box.y1.toFixed(0)})`;
}

function formatBoxNorm(box: { x0: number; y0: number; x1: number; y1: number }) {
  return `(${box.x0.toFixed(3)}, ${box.y0.toFixed(3)}) → (${box.x1.toFixed(3)}, ${box.y1.toFixed(3)})`;
}

function formatMetadataValue(value: unknown): string {
  if (value == null || value === "") return "—";
  if (typeof value === "number") {
    return Number.isInteger(value) ? String(value) : value.toFixed(3);
  }
  return String(value);
}
