"use client";

import { useEffect, useRef, useState } from "react";
import * as pdfjsLib from "pdfjs-dist";
import type { PDFDocumentProxy } from "pdfjs-dist";

pdfjsLib.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.mjs", import.meta.url).toString();

export type RenderedPage = {
  pageIndex: number;
  dataUrl: string;
  width: number;
  height: number;
  rotation: number;
};

export type PageViewportState = {
  scale: number;
  width: number;
  height: number;
  rotation: number;
};

export function usePdfViewer(file: File | null, zoom: number) {
  const [pages, setPages] = useState<RenderedPage[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const documentRef = useRef<PDFDocumentProxy | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function loadPdf() {
      if (!file) {
        setPages([]);
        setError(null);
        return;
      }

      setLoading(true);
      setError(null);
      setPages([]);

      try {
        const buffer = await file.arrayBuffer();
        const pdfDocument = await pdfjsLib.getDocument({ data: buffer }).promise;
        documentRef.current = pdfDocument;
        const renderedPages: RenderedPage[] = [];

        for (let index = 1; index <= pdfDocument.numPages; index += 1) {
          const page = await pdfDocument.getPage(index);
          const viewport = page.getViewport({ scale: zoom, rotation: page.rotate });
          const canvas = globalThis.document.createElement("canvas");
          const context = canvas.getContext("2d");
          if (!context) {
            throw new Error("Unable to create canvas context");
          }

          canvas.width = viewport.width;
          canvas.height = viewport.height;
          await page.render({ canvasContext: context, viewport }).promise;
          renderedPages.push({
            pageIndex: index - 1,
            dataUrl: canvas.toDataURL("image/png"),
            width: viewport.width,
            height: viewport.height,
            rotation: page.rotate,
          });
        }

        if (!cancelled) {
          setPages(renderedPages);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load PDF");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void loadPdf();
    return () => {
      cancelled = true;
      documentRef.current?.destroy();
      documentRef.current = null;
    };
  }, [file, zoom]);

  return { pages, loading, error };
}
