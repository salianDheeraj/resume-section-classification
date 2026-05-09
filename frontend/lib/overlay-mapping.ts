import type { BoundingBox, PageSize } from "./visualization-types";

export type ViewportBox = BoundingBox & {
  width: number;
  height: number;
};

export function clamp01(value: number): number {
  if (value < 0) return 0;
  if (value > 1) return 1;
  return value;
}

export function normalizedToViewportBox(normalized: BoundingBox, pageSize: PageSize): ViewportBox {
  return {
    x0: normalized.x0 * pageSize.width,
    y0: normalized.y0 * pageSize.height,
    x1: normalized.x1 * pageSize.width,
    y1: normalized.y1 * pageSize.height,
    width: (normalized.x1 - normalized.x0) * pageSize.width,
    height: (normalized.y1 - normalized.y0) * pageSize.height,
  };
}

export function rawToViewportBox(raw: BoundingBox, pageSize: PageSize): ViewportBox {
  return {
    x0: raw.x0,
    y0: raw.y0,
    x1: raw.x1,
    y1: raw.y1,
    width: raw.x1 - raw.x0,
    height: raw.y1 - raw.y0,
  };
}

export function fitBoxToViewport(box: ViewportBox, viewportWidth: number, viewportHeight: number): ViewportBox {
  const scaleX = viewportWidth / Math.max(box.x1, 1);
  const scaleY = viewportHeight / Math.max(box.y1, 1);
  const scale = Math.min(scaleX, scaleY);
  return {
    x0: box.x0 * scale,
    y0: box.y0 * scale,
    x1: box.x1 * scale,
    y1: box.y1 * scale,
    width: box.width * scale,
    height: box.height * scale,
  };
}
