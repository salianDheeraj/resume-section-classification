import type { VisualizationDocument } from "./visualization-types";

export const sampleDocument: VisualizationDocument = {
  documentId: "demo-resume-001",
  parserVersion: "0.1.0",
  pages: [
    {
      pageIndex: 0,
      width: 612,
      height: 792,
      overlays: [
        {
          id: "raw-block-1",
          kind: "raw",
          pageIndex: 0,
          bbox: { x0: 48, y0: 56, x1: 564, y1: 96 },
          extractionIndex: 0,
          trace: { stage: "extraction", event: "block_extracted", traceId: "trace-raw-1" },
        },
        {
          id: "region-1",
          kind: "region",
          pageIndex: 0,
          bbox: { x0: 44, y0: 48, x1: 572, y1: 220 },
          regionId: "region_p0000_r0000",
          confidence: 0.92,
          trace: { stage: "grouping", event: "region_formed", traceId: "trace-region-1" },
        },
        {
          id: "reading-1",
          kind: "reading-order",
          pageIndex: 0,
          bbox: { x0: 48, y0: 56, x1: 564, y1: 96 },
          inferredOrder: 0,
          trace: { stage: "reading_graph", event: "node_ordered", traceId: "trace-order-1" },
        },
        {
          id: "heading-1",
          kind: "heading",
          pageIndex: 0,
          bbox: { x0: 48, y0: 56, x1: 270, y1: 96 },
          label: "Experience",
          confidence: 0.84,
          trace: { stage: "headings", event: "candidate_heading", traceId: "trace-heading-1" },
        },
        {
          id: "unclassified-1",
          kind: "unclassified",
          pageIndex: 0,
          bbox: { x0: 48, y0: 232, x1: 324, y1: 280 },
          label: "Unknown block cluster",
          trace: { stage: "grouping", event: "unknown_region", traceId: "trace-unknown-1" },
        },
      ],
    },
  ],
};
