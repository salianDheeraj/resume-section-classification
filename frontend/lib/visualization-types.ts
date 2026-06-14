export type OverlayKind = "heading-feature" | "raw" | "region" | "reading-order" | "heading" | "unclassified" | "section" | "entry-interior" | "runtime-cluster" | "alignment-cluster" | "containment-valley" | "penalty-crossing" | "vector-divider" | "containment-graphic" | "graphic-penalty-crossing" | "localized-x-valley";

export type VisualizationMode = "heading-features" | "semantic-sections" | "child-groups" | "raw-regions" | "entry-structure";

export type TraceMetadata = {
  traceId?: string;
  stage?: string;
  event?: string;
  createdAt?: string;
  details?: Record<string, unknown>;
};

export type BoundingBox = {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
};

export type PageSize = {
  width: number;
  height: number;
};

export type OverlayItem = {
  id: string;
  kind: OverlayKind;
  pageIndex: number;
  bbox: BoundingBox;
  rawBBox?: BoundingBox;
  normalizedBBox?: BoundingBox;
  viewportBBox?: BoundingBox;
  pageWidth?: number;
  pageHeight?: number;
  viewportWidth?: number;
  viewportHeight?: number;
  zoom?: number;
  sourcePdfId?: string;
  regionId?: string;
  extractionIndex?: number;
  inferredOrder?: number;
  label?: string;
  textPreview?: string | null;
  fontSize?: number | null;
  confidence?: number;
  trace?: TraceMetadata;
  raw?: Record<string, unknown>;
  metadata?: Record<string, unknown>;
  transformChain?: Array<{
    stage: string;
    inputBBox: BoundingBox;
    outputBBox: BoundingBox;
    calculation: Record<string, number>;
  }>;
  validationIssues?: string[];
};

export type VisualizedPage = {
  pageIndex: number;
  width: number;
  height: number;
  rotation?: number;
  overlays: OverlayItem[];
  viewportWidth?: number;
  viewportHeight?: number;
  overlayCount?: number;
  rawBlockCount?: number;
  regionCount?: number;
  readingOrderCount?: number;
  unknownRegionCount?: number;
};

export type VisualizationDocument = {
  documentId: string;
  parserVersion?: string;
  pages: VisualizedPage[];
  sourcePdfId?: string;
  metrics?: Record<string, unknown>;
  comparisons?: Array<Record<string, unknown>>;
};
