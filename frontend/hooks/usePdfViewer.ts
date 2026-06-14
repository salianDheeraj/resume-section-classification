"use client";

import { useEffect, useRef, useState } from "react";

export type RenderedPage = {
  pageIndex: number;
  dataUrl: string;
  width: number;
  height: number;
  rotation: number;
};

export function usePdfViewer(file: File | null, zoom: number) {
  const [pages, setPages] = useState<RenderedPage[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const documentRef = useRef<any>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const renderTasksRef = useRef<any[]>([]);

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
        // Use legacy build to avoid "Please use the legacy build in Node.js environments" warning
        // @ts-ignore
        const pdfjsLib = await import("pdfjs-dist/legacy/build/pdf");

        // Set worker — dynamic import prevents SSR issues
        const workerUrl = new URL(
          "pdfjs-dist/legacy/build/pdf.worker.mjs",
          import.meta.url
        ).toString();
        pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;

        const buffer = await file.arrayBuffer();
        const pdfDocument = await pdfjsLib.getDocument({ data: buffer }).promise;
        documentRef.current = pdfDocument;

        // Cap scale to prevent massive memory usage
        const scale = Math.min(2.0, Math.max(0.8, zoom));

        for (let index = 1; index <= pdfDocument.numPages; index += 1) {
          if (cancelled) break;

          const page = await pdfDocument.getPage(index);
          const viewport = page.getViewport({ scale, rotation: page.rotate });
          const canvas = globalThis.document.createElement("canvas");
          const context = canvas.getContext("2d");

          if (!context) {
            throw new Error("Unable to create canvas context");
          }

          canvas.width = viewport.width;
          canvas.height = viewport.height;

          // Render page
          const renderTask = page.render({ canvasContext: context, viewport });
          renderTasksRef.current.push(renderTask);
          await renderTask.promise;

          if (cancelled) {
            // Clean canvas memory immediately
            canvas.width = 0;
            canvas.height = 0;
            break;
          }

          const renderedPage = {
            pageIndex: index - 1,
            dataUrl: canvas.toDataURL("image/jpeg", 0.85),
            width: viewport.width,
            height: viewport.height,
            rotation: page.rotate,
          };

          // Clean canvas memory
          canvas.width = 0;
          canvas.height = 0;

          // Update page state incrementally
          if (!cancelled) {
            setPages((prev) => {
              // Ensure we don't duplicate page indexes if state updates trigger fast reload
              const filtered = prev.filter((p) => p.pageIndex !== renderedPage.pageIndex);
              return [...filtered, renderedPage].sort((a, b) => a.pageIndex - b.pageIndex);
            });
          }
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
      // Cancel all active render tasks
      renderTasksRef.current.forEach((task) => {
        try {
          task.cancel();
        } catch (_) {}
      });
      renderTasksRef.current = [];

      if (documentRef.current) {
        documentRef.current.destroy().catch(() => {});
        documentRef.current = null;
      }
    };
  }, [file, zoom]);

  return { pages, loading, error };
}
