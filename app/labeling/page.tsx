"use client";

import React, { useEffect, useState, useMemo, useRef, memo } from "react";
import { usePdfViewer, RenderedPage } from "@/hooks/usePdfViewer";

// Define TypeScript interfaces matching backend response models
interface BlockFeatureVector {
  block_id: string;
  resume_id: string;
  page_index: number;
  block_index: number;
  text: string;
  font_size: number;
  font_size_percentile: number;
  is_bold: number;
  is_italic: number;
  caps_ratio: number;
  word_count: number;
  line_count: number;
  char_count: number;
  contains_colon: number;
  contains_date: number;
  contains_bullet: number;
  x0: number;
  y0: number;
  width: number;
  height: number;
  gap_above: number;
  gap_below: number;
  prev_font_size: number;
  prev_word_count: number;
  prev_block_has_bullet: number;
  next_font_size: number;
  next_word_count: number;
  next_line_count: number;
  next_gap: number;
  next_block_has_bullet: number;
  font_size_change: number;
  indent_change: number;
  alignment_change: number;
}

interface BlockItem {
  block_id: string;
  page_index: number;
  block_index: number;
  text: string;
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  features: BlockFeatureVector;
}

interface PageInfo {
  page_index: number;
  width: number;
  height: number;
}

interface LabelData {
  section_type: string | null;
  role: string | null;
  parent_id: string | null;
  metadata: Record<string, unknown>;
}

interface ResumeBlocksResponse {
  resume_id: string;
  pages: PageInfo[];
  blocks: BlockItem[];
  labels: Record<string, LabelData>;
}

interface ResumeInfo {
  resume_id: string;
  filename: string;
  category: string;
  directory: string;
  labeled_count: number;
  file_size_bytes: number;
}

const getSectionStyle = (sectionType: string | null): string => {
  if (!sectionType) return "border border-dashed border-slate-400/30 hover:border-amber-400 hover:bg-amber-400/5";
  const upper = sectionType.toUpperCase();
  if (upper.includes("EDUCATION") || upper.includes("ACADEMIC") || upper.includes("UNIVERSITY") || upper.includes("COLLEGE") || upper.includes("SCHOOL") || upper.includes("COURSE")) {
    return "border-purple-500 bg-purple-500/10";
  }
  if (upper.includes("EXPERIENCE") || upper.includes("WORK") || upper.includes("EMPLOYMENT") || upper.includes("HISTORY") || upper.includes("PROJECT") || upper.includes("CAREER")) {
    return "border-emerald-500 bg-emerald-500/10";
  }
  if (upper.includes("SKILL") || upper.includes("TECHNICAL") || upper.includes("STRENGTH") || upper.includes("EXPERTISE") || upper.includes("LANGUAGE") || upper.includes("TOOL") || upper.includes("TECHNOLOGY")) {
    return "border-blue-500 bg-blue-500/10";
  }
  if (upper.includes("PERSONAL") || upper.includes("CONTACT") || upper.includes("DETAILS") || upper.includes("ABOUT") || upper.includes("PROFILE") || upper.includes("INTEREST") || upper.includes("HOBBY") || upper.includes("SOCIAL")) {
    return "border-pink-500 bg-pink-500/10";
  }
  return "border-amber-500 bg-amber-500/10";
};

const getSectionColor = (sectionType: string | null): string => {
  if (!sectionType) return "border-slate-500 bg-slate-500/5 text-slate-400";
  const upper = sectionType.toUpperCase();
  if (upper.includes("EDUCATION") || upper.includes("ACADEMIC") || upper.includes("UNIVERSITY") || upper.includes("COLLEGE") || upper.includes("SCHOOL") || upper.includes("COURSE")) {
    return "border-purple-500 bg-purple-500/5 text-purple-400";
  }
  if (upper.includes("EXPERIENCE") || upper.includes("WORK") || upper.includes("EMPLOYMENT") || upper.includes("HISTORY") || upper.includes("PROJECT") || upper.includes("CAREER")) {
    return "border-emerald-500 bg-emerald-500/5 text-emerald-400";
  }
  if (upper.includes("SKILL") || upper.includes("TECHNICAL") || upper.includes("STRENGTH") || upper.includes("EXPERTISE") || upper.includes("LANGUAGE") || upper.includes("TOOL") || upper.includes("TECHNOLOGY")) {
    return "border-blue-500 bg-blue-500/5 text-blue-400";
  }
  if (upper.includes("PERSONAL") || upper.includes("CONTACT") || upper.includes("DETAILS") || upper.includes("ABOUT") || upper.includes("PROFILE") || upper.includes("INTEREST") || upper.includes("HOBBY") || upper.includes("SOCIAL")) {
    return "border-pink-500 bg-pink-500/5 text-pink-400";
  }
  return "border-amber-500 bg-amber-500/5 text-amber-400";
};

const getSectionIcon = (sectionType: string | null): string => {
  if (!sectionType) return "📌";
  const upper = sectionType.toUpperCase();
  if (upper.includes("EDUCATION") || upper.includes("ACADEMIC") || upper.includes("UNIVERSITY") || upper.includes("COLLEGE") || upper.includes("SCHOOL") || upper.includes("COURSE")) {
    return "🎓";
  }
  if (upper.includes("EXPERIENCE") || upper.includes("WORK") || upper.includes("EMPLOYMENT") || upper.includes("HISTORY") || upper.includes("PROJECT") || upper.includes("CAREER")) {
    return "💼";
  }
  if (upper.includes("SKILL") || upper.includes("TECHNICAL") || upper.includes("STRENGTH") || upper.includes("EXPERTISE") || upper.includes("LANGUAGE") || upper.includes("TOOL") || upper.includes("TECHNOLOGY")) {
    return "🛠️";
  }
  if (upper.includes("PERSONAL") || upper.includes("CONTACT") || upper.includes("DETAILS") || upper.includes("ABOUT") || upper.includes("PROFILE") || upper.includes("INTEREST") || upper.includes("HOBBY") || upper.includes("SOCIAL")) {
    return "👤";
  }
  return "📌";
};

interface SectionPopup {
  x: number; y: number;
  placement?: 'above' | 'below';
  blockIds: string[];
  boxCoords: { x0: number; y0: number; x1: number; y1: number };
  pageIndex: number;
}

interface VirtualizedPageProps {
  page: PageInfo;
  zoom: number;
  rendered: RenderedPage | undefined;
  pageBlocks: BlockItem[];
  labels: Record<string, LabelData>;
  selectedBlockId: string | null;
  setSelectedBlockId: (id: string | null) => void;
  onPageMouseDown: (e: React.MouseEvent<HTMLDivElement>, pageIndex: number) => void;
  activePopupBlockIds?: string[];
  selectedHeadingBlockId?: string | null;
  setSelectedHeadingBlockId?: (id: string | null) => void;
  activePopupBoxCoords?: { x0: number; y0: number; x1: number; y1: number } | null;
  activePopupPageIndex?: number | null;
  onSaveSectionBulk: (
    blockIds: string[],
    sectionType: string | null,
    boxCoords?: { x0: number; y0: number; x1: number; y1: number },
    headingBlockId?: string | null
  ) => Promise<void>;
  setSectionPopup: (popup: SectionPopup | null) => void;
}

const VirtualizedPage = memo(({
  page,
  zoom,
  rendered,
  pageBlocks,
  labels,
  selectedBlockId,
  setSelectedBlockId,
  onPageMouseDown,
  activePopupBlockIds,
  selectedHeadingBlockId,
  setSelectedHeadingBlockId,
  activePopupBoxCoords,
  activePopupPageIndex,
  onSaveSectionBulk,
  setSectionPopup
}: VirtualizedPageProps) => {
  const [isVisible, setIsVisible] = useState(false);
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const observer = new IntersectionObserver(
      ([entry]) => {
        setIsVisible(entry.isIntersecting);
      },
      {
        root: null,
        rootMargin: "600px",
        threshold: 0.01
      }
    );

    if (ref.current) {
      observer.observe(ref.current);
    }

    return () => {
      observer.disconnect();
    };
  }, []);

  const sectionBoxes = useMemo(() => {
    const boxesMap = new Map<string, { section_type: string; x0: number; y0: number; x1: number; y1: number }>();
    pageBlocks.forEach((block) => {
      const label = labels[block.block_id];
      if (label && label.section_type && label.metadata && label.metadata.section_box_id) {
        const boxId = label.metadata.section_box_id as string;
        if (!boxesMap.has(boxId)) {
          boxesMap.set(boxId, {
            section_type: label.section_type,
            x0: Number(label.metadata.box_x0),
            y0: Number(label.metadata.box_y0),
            x1: Number(label.metadata.box_x1),
            y1: Number(label.metadata.box_y1),
          });
        }
      }
    });
    return Array.from(boxesMap.entries());
  }, [pageBlocks, labels]);

  const effectivePdfScale = Math.min(2.0, Math.max(0.8, zoom));
  const nativeWidth = rendered ? rendered.width / effectivePdfScale : page.width;
  const nativeHeight = rendered ? rendered.height / effectivePdfScale : page.height;

  const width = nativeWidth * zoom;
  const height = nativeHeight * zoom;

  return (
    <div
      ref={ref}
      className="relative shadow-2xl border border-slate-800 bg-white"
      style={{ width, height, cursor: 'url("data:image/svg+xml;utf8,<svg xmlns=\'http://www.w3.org/2000/svg\' width=\'32\' height=\'32\' viewBox=\'0 0 32 32\'><line x1=\'16\' y1=\'2\' x2=\'16\' y2=\'30\' stroke=\'%2300e5ff\' stroke-width=\'2.5\' stroke-linecap=\'round\'/><line x1=\'2\' y1=\'16\' x2=\'30\' y2=\'16\' stroke=\'%2300e5ff\' stroke-width=\'2.5\' stroke-linecap=\'round\'/><line x1=\'16\' y1=\'2\' x2=\'16\' y2=\'30\' stroke=\'%23000000\' stroke-width=\'0.8\' stroke-linecap=\'round\'/><line x1=\'2\' y1=\'16\' x2=\'30\' y2=\'16\' stroke=\'%23000000\' stroke-width=\'0.8\' stroke-linecap=\'round\'/><circle cx=\'16\' cy=\'16\' r=\'3\' fill=\'none\' stroke=\'%2300e5ff\' stroke-width=\'2\'/></svg>") 16 16, crosshair' }}
      onMouseDown={(e) => onPageMouseDown(e, page.page_index)}
    >
      {/* Selection Box for DOM drawing — hidden initially, shown during drag */}
      <div className="selection-box absolute pointer-events-none z-30" style={{ display: 'none', border: '3px solid #00e5ff', background: 'rgba(0,229,255,0.08)', boxShadow: '0 0 0 1px rgba(0,229,255,0.5)' }} />

      {/* Active Popup / Selection Box that is currently being annotated — cyan outline */}
      {activePopupPageIndex === page.page_index && activePopupBoxCoords && (
        <div
          style={{
            position: "absolute",
            left: activePopupBoxCoords.x0 * zoom,
            top: activePopupBoxCoords.y0 * zoom,
            width: (activePopupBoxCoords.x1 - activePopupBoxCoords.x0) * zoom,
            height: (activePopupBoxCoords.y1 - activePopupBoxCoords.y0) * zoom,
            border: '3px solid #7c3aed',
            background: 'rgba(124,58,237,0.12)',
            boxShadow: '0 0 0 2px rgba(124,58,237,0.3), inset 0 0 0 1px rgba(124,58,237,0.2)',
            pointerEvents: 'none',
            borderRadius: '6px',
            zIndex: 30,
          }}
        />
      )}

      {isVisible ? (
        <>
          {rendered ? (
            <img
              src={rendered.dataUrl}
              width={width}
              height={height}
              alt={`Page ${page.page_index + 1}`}
              className="absolute inset-0 pointer-events-none select-none"
            />
          ) : (
            <div className="absolute inset-0 bg-slate-900 flex items-center justify-center text-xs font-mono text-slate-400">
              Rendering PDF page {page.page_index + 1}...
            </div>
          )}

          {/* Render Saved Section Bounding Boxes for Visual Reference */}
          {sectionBoxes.map(([boxId, box]) => {
            const left = box.x0 * zoom;
            const top = box.y0 * zoom;
            const w = (box.x1 - box.x0) * zoom;
            const h = (box.y1 - box.y0) * zoom;

            const colors = getSectionColor(box.section_type);

            return (
              <div
                key={boxId}
                style={{
                  position: "absolute",
                  left,
                  top,
                  width: w,
                  height: h,
                  pointerEvents: "none"
                }}
                className={`border-2 border-solid rounded-lg z-10 transition duration-150 ${colors}`}
              >
                <span className="absolute -top-5 left-1 text-[10px] font-extrabold px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700 uppercase tracking-wide whitespace-nowrap">
                  {getSectionIcon(box.section_type)} {box.section_type}
                </span>
              </div>
            );
          })}

          {pageBlocks.map((block) => {
            const lbl = labels[block.block_id];
            const sectionType = lbl?.section_type;
            const role = lbl?.role;
            const isSelected = selectedBlockId === block.block_id;
            const isSelectableHeading = activePopupBlockIds?.includes(block.block_id);

            let border = "border border-dashed border-slate-400/30 hover:border-amber-400 hover:bg-amber-400/5";
            if (sectionType) border = `border-2 ${getSectionStyle(sectionType)}`;
            
            if (isSelectableHeading) {
              const isCandidate = selectedHeadingBlockId === block.block_id;
              if (isCandidate) {
                border = "border-2 border-emerald-400 bg-emerald-500/10 cursor-pointer ring-2 ring-emerald-500/50 animate-pulse z-20";
              } else {
                border = "border-2 border-violet-500/60 bg-violet-500/5 hover:border-emerald-400 hover:bg-emerald-500/10 cursor-pointer ring-2 ring-violet-500/30";
              }
            } else {
              if (role === "HEADING") {
                border += " ring-2 ring-amber-500/80 border-amber-400/80 bg-amber-500/5";
              } else if (role === "SUB_HEADING") {
                border += " ring-2 ring-cyan-500/80 border-cyan-400/80 bg-cyan-500/5";
              }
            }
            if (isSelected) {
              border += " ring-2 ring-rose-500 ring-offset-1 ring-offset-slate-950 border-solid z-20";
            }

            return (
              <div
                key={block.block_id}
                id={`block-overlay-${block.block_id}`}
                data-block-id={block.block_id}
                onMouseDown={(e) => {
                  e.stopPropagation();
                }}
                onClick={(e) => {
                  e.stopPropagation();
                  if (isSelectableHeading) {
                    if (onSaveSectionBulk && setSectionPopup) {
                      onSaveSectionBulk(
                        activePopupBlockIds || [],
                        block.text.trim(),
                        activePopupBoxCoords || undefined,
                        block.block_id
                      );
                      setSectionPopup(null);
                      if (setSelectedHeadingBlockId) {
                        setSelectedHeadingBlockId(null);
                      }
                    }
                  } else {
                    setSelectedBlockId(block.block_id);
                  }
                }}
                style={{
                  position: "absolute",
                  left: block.x0 * zoom,
                  top: block.y0 * zoom,
                  width: (block.x1 - block.x0) * zoom,
                  height: (block.y1 - block.y0) * zoom
                }}
                className={`block-overlay group transition duration-100 cursor-pointer ${border}`}
                title={`${sectionType || "No section"} | ${role || "Unassigned"}`}
              >
                {sectionType && (
                  <span className="absolute -top-4 left-0 text-[9px] font-bold px-1 rounded bg-slate-900/90 text-slate-300 pointer-events-none whitespace-nowrap">
                    {getSectionIcon(sectionType)} {sectionType.length > 20 ? `${sectionType.substring(0, 17)}...` : sectionType}{role ? ` · ${role}` : ""}
                  </span>
                )}
                <span className="absolute -top-3.5 -left-1 text-[8px] font-bold font-mono px-1 rounded bg-slate-900 border border-slate-700 text-slate-300 pointer-events-none opacity-0 group-hover:opacity-100 z-10">
                  #{block.block_index}
                </span>
              </div>
            );
          })}
        </>
      ) : (
        <div className="absolute inset-0 bg-slate-950/20 flex items-center justify-center text-xs font-mono text-slate-500">
          Page {page.page_index + 1} (Scroll to load)
        </div>
      )}
    </div>
  );
});

VirtualizedPage.displayName = "VirtualizedPage";

// Unsaved changes protection dialog state
interface UnsavedDialog {
  pendingResume: ResumeInfo;
}

export default function LabelingPage() {
  const [resumes, setResumes] = useState<ResumeInfo[]>([]);
  const [selectedResume, setSelectedResume] = useState<ResumeInfo | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [directoryFilter, setDirectoryFilter] = useState("ALL");
  const [categoryFilter, setCategoryFilter] = useState("ALL");
  const [onlyPreprocessed, setOnlyPreprocessed] = useState(false);
  const [page, setPage] = useState(0);
  const PAGE_SIZE = 50;
  const [zoom, setZoom] = useState(1.3);

  // Loading and error states
  const [loadingResumes, setLoadingResumes] = useState(false);
  const [loadingBlocks, setLoadingBlocks] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Active resume data
  const [pages, setPages] = useState<PageInfo[]>([]);
  const [blocks, setBlocks] = useState<BlockItem[]>([]);
  const [labels, setLabels] = useState<Record<string, LabelData>>({});
  const [selectedBlockId, setSelectedBlockId] = useState<string | null>(null);
  const [selectedHeadingBlockId, setSelectedHeadingBlockId] = useState<string | null>(null);

  // Unsaved changes tracking
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
  const [unsavedDialog, setUnsavedDialog] = useState<UnsavedDialog | null>(null);
  const [clearConfirmOpen, setClearConfirmOpen] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  // Selection box refs for DOM drawing
  const dragStartRef = useRef<{ x: number; y: number; pageIndex: number } | null>(null);
  const isDraggingRef = useRef(false);
  const [sectionPopup, setSectionPopup] = useState<SectionPopup | null>(null);
  const [customHeading, setCustomHeading] = useState("");
  
  // PDF processing states
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const { pages: renderedPages, loading: renderingPdf, error: pdfError } = usePdfViewer(pdfFile, zoom);

  const handlePageMouseDown = (e: React.MouseEvent<HTMLDivElement>, pageIndex: number) => {
    if (e.button !== 0) return;
    // Do NOT clear sectionPopup here — that would destroy the box when clicking blocks inside it.
    // We only clear it when the user actually starts a NEW drag (see inside handleMouseUp).

    const container = e.currentTarget;
    const box = container.querySelector<HTMLDivElement>(".selection-box");
    if (!box) return;

    const rect = container.getBoundingClientRect();
    const startX = e.clientX - rect.left;
    const startY = e.clientY - rect.top;

    dragStartRef.current = { x: startX, y: startY, pageIndex };
    isDraggingRef.current = false;

    const handleMouseMove = (moveEvent: MouseEvent) => {
      if (!dragStartRef.current) return;
      
      const currentRect = container.getBoundingClientRect();
      const currentX = moveEvent.clientX - currentRect.left;
      const currentY = moveEvent.clientY - currentRect.top;

      const dx = currentX - dragStartRef.current.x;
      const dy = currentY - dragStartRef.current.y;
      const dist = Math.sqrt(dx * dx + dy * dy);

      if (dist >= 5) {
        if (!isDraggingRef.current) {
          isDraggingRef.current = true;
          container.classList.add("dragging-active");
          box.style.display = "block";
        }

        const left = Math.min(dragStartRef.current.x, currentX);
        const top = Math.min(dragStartRef.current.y, currentY);
        const width = Math.abs(dx);
        const height = Math.abs(dy);

        box.style.left = `${left}px`;
        box.style.top = `${top}px`;
        box.style.width = `${width}px`;
        box.style.height = `${height}px`;
      }
    };

    const handleMouseUp = (upEvent: MouseEvent) => {
      window.removeEventListener("mousemove", handleMouseMove);
      window.removeEventListener("mouseup", handleMouseUp);

      if (!dragStartRef.current) return;

      container.classList.remove("dragging-active");
      box.style.display = "none";
      box.style.width = "0px";
      box.style.height = "0px";

      const currentRect = container.getBoundingClientRect();
      const currentX = upEvent.clientX - currentRect.left;
      const currentY = upEvent.clientY - currentRect.top;

      const dx = currentX - dragStartRef.current.x;
      const dy = currentY - dragStartRef.current.y;
      const dist = Math.sqrt(dx * dx + dy * dy);

      if (dist >= 5) {
        // It was a NEW drag-selection → clear any old popup and start fresh
        setSectionPopup(null);
        setSelectedHeadingBlockId(null);

        // Prevent the subsequent click from changing block selection
        const preventClick = (clickEvent: MouseEvent) => {
          clickEvent.stopImmediatePropagation();
          clickEvent.preventDefault();
          window.removeEventListener("click", preventClick, true);
        };
        window.addEventListener("click", preventClick, true);

        const selX0 = Math.min(dragStartRef.current.x, currentX) / zoom;
        const selY0 = Math.min(dragStartRef.current.y, currentY) / zoom;
        const selX1 = Math.max(dragStartRef.current.x, currentX) / zoom;
        const selY1 = Math.max(dragStartRef.current.y, currentY) / zoom;

        const pageBlocks = blocks.filter((b) => b.page_index === pageIndex);
        const selected = pageBlocks.filter((b) => {
          const bx = (b.x0 + b.x1) / 2;
          const by = (b.y0 + b.y1) / 2;
          return bx >= selX0 && bx <= selX1 && by >= selY0 && by <= selY1;
        });

        if (selected.length > 0) {
          const startYViewport = upEvent.clientY - (currentY - dragStartRef.current.y);
          const boxBottomV = Math.max(startYViewport, upEvent.clientY);
          const boxTopV = Math.min(startYViewport, upEvent.clientY);
          
          const popupWidth = 320;
          let popupX = Math.max(10, Math.min(upEvent.clientX, window.innerWidth - popupWidth - 10));

          let placement: 'above' | 'below' = 'below';
          let popupY = boxBottomV + 10;
          
          if (popupY + 480 > window.innerHeight) {
            if (boxTopV > window.innerHeight - boxBottomV) {
              placement = 'above';
              popupY = window.innerHeight - boxTopV + 10;
            } else {
              popupY = Math.max(10, window.innerHeight - 480);
            }
          }

          setSectionPopup({
            x: popupX,
            y: popupY,
            placement,
            blockIds: selected.map((b) => b.block_id),
            boxCoords: { x0: selX0, y0: selY0, x1: selX1, y1: selY1 },
            pageIndex: pageIndex
          });
        }
      }

      dragStartRef.current = null;
      isDraggingRef.current = false;
    };

    window.addEventListener("mousemove", handleMouseMove);
    window.addEventListener("mouseup", handleMouseUp);
  };

  // Active filter lists
  const categories = useMemo(() => {
    const set = new Set(resumes.map((r) => r.category));
    return Array.from(set).sort();
  }, [resumes]);

  // Load list of resumes on mount or when onlyPreprocessed filter changes
  useEffect(() => {
    fetchResumes();
  }, [onlyPreprocessed]);

  // Reset page to 0 when local filters change
  useEffect(() => {
    setPage(0);
  }, [searchQuery, directoryFilter, categoryFilter]);

  async function fetchResumes() {
    setLoadingResumes(true);
    setError(null);
    try {
      const res = await fetch(`/api/labeling/resumes?only_preprocessed=${onlyPreprocessed}`, { cache: "no-store" });
      if (!res.ok) throw new Error("Failed to fetch resumes");
      const data = await res.json();
      setResumes(data);
      setPage(0);
    } catch (err: any) {
      setError(err.message || "Failed to load resumes");
    } finally {
      setLoadingResumes(false);
    }
  }

  // Warn on browser close/refresh if unsaved
  useEffect(() => {
    const handler = (e: BeforeUnloadEvent) => {
      if (hasUnsavedChanges) {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [hasUnsavedChanges]);

  // Load a resume, loading fresh data from backend (no unsaved state)
  async function loadResume(resume: ResumeInfo) {
    setSelectedResume(resume);
    setSelectedBlockId(null);
    setSelectedHeadingBlockId(null);
    setSectionPopup(null);
    setBlocks([]);
    setPages([]);
    setLabels({});
    setPdfFile(null);
    setHasUnsavedChanges(false);
    setLoadingBlocks(true);
    setError(null);

    try {
      // 1. Fetch blocks and features
      const blocksRes = await fetch(`/api/labeling/resumes/blocks?resume_id=${encodeURIComponent(resume.resume_id)}`, { cache: "no-store" });
      if (!blocksRes.ok) {
        const errDetail = await blocksRes.json();
        throw new Error(errDetail.detail || "Failed to parse blocks");
      }
      const blocksData: ResumeBlocksResponse = await blocksRes.json();
      setPages(blocksData.pages);
      setBlocks(blocksData.blocks);
      // Load persisted labels from server — these are the saved baseline
      setLabels(blocksData.labels);

      // 2. Download original PDF to render client-side
      const pdfRes = await fetch(`/api/labeling/resumes/download?resume_id=${encodeURIComponent(resume.resume_id)}`, { cache: "no-store" });
      if (!pdfRes.ok) throw new Error("Failed to download PDF for rendering");
      const blob = await pdfRes.blob();
      const file = new File([blob], resume.filename, { type: "application/pdf" });
      setPdfFile(file);

    } catch (err: any) {
      setError(err.message || "Failed to load resume details");
    } finally {
      setLoadingBlocks(false);
    }
  }

  // Guard: if there are unsaved changes, show dialog instead of switching
  function selectResume(resume: ResumeInfo) {
    if (hasUnsavedChanges && selectedResume?.resume_id !== resume.resume_id) {
      setUnsavedDialog({ pendingResume: resume });
    } else {
      loadResume(resume);
    }
  }

  // Save/Delete labels
  async function saveRole(blockId: string, role: "HEADING" | "SUB_HEADING" | null) {
    if (!selectedResume) return;
    const existing = labels[blockId] || { section_type: null, role: null, parent_id: null, metadata: {} };
    const payload = {
      resume_id: selectedResume.resume_id,
      block_id: blockId,
      role,
      section_type: existing.section_type,
      parent_id: existing.parent_id,
      metadata: existing.metadata || {}
    };
    try {
      const res = await fetch("/api/labeling/labels", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (!res.ok) throw new Error("Failed to save label");
      const newLabel: LabelData = { section_type: existing.section_type, role, parent_id: existing.parent_id, metadata: existing.metadata || {} };
      setLabels((prev) => {
        const next = { ...prev };
        if (newLabel.section_type === null && newLabel.role === null && newLabel.parent_id === null) {
          delete next[blockId];
        } else {
          next[blockId] = newLabel;
        }

        // Sync count in sidebar
        const non_empty_count = Object.values(next).filter(
          (l) => !(l.section_type === null && l.role === null && l.parent_id === null)
        ).length;
        setResumes((prevList) =>
          prevList.map((r) =>
            r.resume_id === selectedResume.resume_id
              ? { ...r, labeled_count: non_empty_count }
              : r
          )
        );
        return next;
      });
      setHasUnsavedChanges(true);
    } catch (err: any) { alert(err.message); }
  }

  async function saveSectionBulk(
    blockIds: string[],
    sectionType: string | null,
    boxCoords?: { x0: number; y0: number; x1: number; y1: number },
    headingBlockId?: string | null
  ) {
    if (!selectedResume) return;

    // Generate a new box ID if we are assigning a section
    const sectionBoxId = sectionType && boxCoords
      ? `box_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`
      : null;

    const updates = blockIds.map((bid) => {
      const existing = labels[bid] || { metadata: {} };
      const metadata = { ...existing.metadata };
      if (sectionBoxId && boxCoords) {
        metadata.section_box_id = sectionBoxId;
        metadata.box_x0 = boxCoords.x0;
        metadata.box_y0 = boxCoords.y0;
        metadata.box_x1 = boxCoords.x1;
        metadata.box_y1 = boxCoords.y1;
      } else if (!sectionType) {
        // Clear box coordinates if section cleared
        delete metadata.section_box_id;
        delete metadata.box_x0;
        delete metadata.box_y0;
        delete metadata.box_x1;
        delete metadata.box_y1;
        delete metadata.heading_source;
      }

      let role = null;
      if (sectionType) {
        if (headingBlockId) {
          role = bid === headingBlockId ? "HEADING" : null;
          metadata.heading_source = "content";
        } else {
          // If no headingBlockId, this section is named using predefined or custom options.
          // Clear any existing roles in this block because there is no heading.
          role = null;
          const predefinedTypes = ["EDUCATION", "EXPERIENCE", "SKILLS", "PERSONAL_DETAILS", "MISCELLANEOUS"];
          metadata.heading_source = predefinedTypes.includes(sectionType) ? "predefined" : "custom";
        }
      } else {
        role = null;
        delete metadata.heading_source;
      }

      return {
        block_id: bid,
        section_type: sectionType,
        role,
        parent_id: labels[bid]?.parent_id ?? null,
        metadata,
      };
    });

    try {
      const res = await fetch("/api/labeling/labels/bulk", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ resume_id: selectedResume.resume_id, updates })
      });
      if (!res.ok) throw new Error("Failed to bulk save");
      setLabels((prev) => {
        const next = { ...prev };
        updates.forEach((u) => {
          if (u.section_type === null && u.role === null && u.parent_id === null) {
            delete next[u.block_id];
          } else {
            next[u.block_id] = {
              section_type: u.section_type,
              role: u.role,
              parent_id: u.parent_id,
              metadata: u.metadata,
            };
          }
        });

        // Sync count in sidebar
        const non_empty_count = Object.values(next).filter(
          (l) => !(l.section_type === null && l.role === null && l.parent_id === null)
        ).length;
        setResumes((prevList) =>
          prevList.map((r) =>
            r.resume_id === selectedResume.resume_id
              ? { ...r, labeled_count: non_empty_count }
              : r
          )
        );
        return next;
      });
      setHasUnsavedChanges(true);
    } catch (err: any) { alert(err.message); }
  }

  // Save all current labels to backend (explicit "Save Labels" action)
  async function saveAllLabels() {
    if (!selectedResume || Object.keys(labels).length === 0) {
      setHasUnsavedChanges(false);
      return;
    }
    setIsSaving(true);
    try {
      const updates = Object.entries(labels).map(([block_id, label]) => ({
        block_id,
        section_type: label.section_type,
        role: label.role,
        parent_id: label.parent_id,
        metadata: label.metadata,
      }));
      const res = await fetch("/api/labeling/labels/bulk", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ resume_id: selectedResume.resume_id, updates })
      });
      if (!res.ok) throw new Error("Failed to save labels");
      setHasUnsavedChanges(false);
    } catch (err: any) {
      alert(err.message || "Failed to save labels");
    } finally {
      setIsSaving(false);
    }
  }

  // Clear ALL labels for the current resume
  async function clearAllLabels() {
    if (!selectedResume) return;
    try {
      const res = await fetch(
        `/api/labeling/labels/resume?resume_id=${encodeURIComponent(selectedResume.resume_id)}`,
        { method: "DELETE" }
      );
      if (!res.ok) throw new Error("Failed to clear labels");
      setLabels({});
      setHasUnsavedChanges(false);
      setResumes((prevList) =>
        prevList.map((r) =>
          r.resume_id === selectedResume.resume_id ? { ...r, labeled_count: 0 } : r
        )
      );
    } catch (err: any) {
      alert(err.message || "Failed to clear labels");
    } finally {
      setClearConfirmOpen(false);
    }
  }

  const handleHeadingBlockSelect = (blockId: string, text: string) => {
    if (!sectionPopup) return;
    // Just set the heading candidate — do NOT close the popup.
    // User must confirm with H key or by clicking a predefined/custom option.
    setSelectedHeadingBlockId(blockId);
  };


  async function deleteLabel(blockId: string) {
    if (!selectedResume) return;
    try {
      const res = await fetch(
        `/api/labeling/labels?resume_id=${encodeURIComponent(selectedResume.resume_id)}&block_id=${encodeURIComponent(blockId)}`,
        { method: "DELETE" }
      );
      if (!res.ok) throw new Error("Failed to delete label");

      setLabels((prev) => {
        const updated = { ...prev };
        delete updated[blockId];
        // Update list counts
        setResumes((prevList) =>
          prevList.map((r) =>
            r.resume_id === selectedResume.resume_id
              ? { ...r, labeled_count: Object.keys(updated).length }
              : r
          )
        );
        return updated;
      });
    } catch (err: any) {
      alert(err.message || "Error deleting label");
    }
  }

  function scrollBlockIntoView(blockId: string) {
    setTimeout(() => {
      const el = document.getElementById(`block-overlay-${blockId}`);
      if (el) {
        el.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    }, 50);
  }

  // Keyboard shortcuts
  useEffect(() => {
    async function handleKeyDown(e: KeyboardEvent) {
      if (document.activeElement?.tagName === "INPUT" || document.activeElement?.tagName === "TEXTAREA" || document.activeElement?.tagName === "SELECT") return;

      const key = e.key.toLowerCase();

      // If the section popup is open, we handle keyboard shortcuts for the popup flow
      if (sectionPopup) {
        if (key === "h") {
          e.preventDefault();
          if (selectedHeadingBlockId) {
            const headingBlock = blocks.find((b) => b.block_id === selectedHeadingBlockId);
            if (headingBlock) {
              await saveSectionBulk(
                sectionPopup.blockIds,
                headingBlock.text.trim(),
                sectionPopup.boxCoords,
                selectedHeadingBlockId
              );
              setSectionPopup(null);
              setSelectedHeadingBlockId(null);
            }
          }
        } else if (e.key === "Escape") {
          e.preventDefault();
          setSectionPopup(null);
          setSelectedHeadingBlockId(null);
        }
        return;
      }

      if (!selectedBlockId || blocks.length === 0) return;
      const currentIndex = blocks.findIndex((b) => b.block_id === selectedBlockId);
      if (currentIndex === -1) return;

      if (key === "h") {
        e.preventDefault();
        saveRole(selectedBlockId, "HEADING");
      } else if (key === "s") {
        e.preventDefault();
        saveRole(selectedBlockId, "SUB_HEADING");
      } else if (key === "u") {
        e.preventDefault();
        saveRole(selectedBlockId, null);
      } else if (e.key === "ArrowDown" || (e.key === "Tab" && !e.shiftKey)) {
        e.preventDefault();
        const nextId = blocks[Math.min(blocks.length - 1, currentIndex + 1)].block_id;
        setSelectedBlockId(nextId);
        scrollBlockIntoView(nextId);
      } else if (e.key === "ArrowUp" || (e.key === "Tab" && e.shiftKey)) {
        e.preventDefault();
        const prevId = blocks[Math.max(0, currentIndex - 1)].block_id;
        setSelectedBlockId(prevId);
        scrollBlockIntoView(prevId);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [selectedBlockId, selectedHeadingBlockId, sectionPopup, blocks, labels, selectedResume]);

  // Filters for resumes in the sidebar
  const filteredResumes = useMemo(() => {
    return resumes.filter((r) => {
      const matchesSearch =
        r.filename.toLowerCase().includes(searchQuery.toLowerCase()) ||
        r.category.toLowerCase().includes(searchQuery.toLowerCase());
      const matchesDir = directoryFilter === "ALL" || r.directory === directoryFilter;
      const matchesCat = categoryFilter === "ALL" || r.category === categoryFilter;
      return matchesSearch && matchesDir && matchesCat;
    });
  }, [resumes, searchQuery, directoryFilter, categoryFilter]);

  const paginatedResumes = useMemo(() => {
    return filteredResumes.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
  }, [filteredResumes, page, PAGE_SIZE]);

  const selectedBlock = useMemo(() => {
    return blocks.find((b) => b.block_id === selectedBlockId) || null;
  }, [blocks, selectedBlockId]);

  const renderedPagesMap = useMemo(() => {
    return new Map(renderedPages.map((p) => [p.pageIndex, p]));
  }, [renderedPages]);

  // Overall label stats
  const totalLabeledBlocks = useMemo(() => {
    return resumes.reduce((acc, curr) => acc + curr.labeled_count, 0);
  }, [resumes]);

  const totalLabeledResumes = useMemo(() => {
    return resumes.filter((r) => r.labeled_count > 0).length;
  }, [resumes]);

  return (
    <div className="h-screen w-screen overflow-hidden bg-slate-950 text-slate-100 flex flex-col font-sans select-none">
      {/* Top Banner Header */}
      <header className="border-b border-slate-800 bg-slate-900/60 backdrop-blur px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-2xl">⚡</span>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white">Heading Detector Labeling Workstation</h1>
            <p className="text-xs text-slate-400 font-mono">Evidence-Based Heading Baseline Collection</p>
          </div>
        </div>
        
        {/* Global Statistics */}
        <div className="flex items-center gap-6 text-sm font-mono bg-slate-950/80 px-4 py-2 border border-slate-800 rounded-lg">
          <div>
            <span className="text-slate-500">Resumes Labeled:</span>{" "}
            <span className="text-amber-400 font-semibold">{totalLabeledResumes}</span>
            <span className="text-slate-600">/{resumes.length}</span>
          </div>
          <div className="h-4 w-px bg-slate-800"></div>
          <div>
            <span className="text-slate-500">Total Labels:</span>{" "}
            <span className="text-emerald-400 font-semibold">{totalLabeledBlocks}</span>
          </div>
        </div>
      </header>

      {/* Workspace Area */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Sidebar: Resume Finder */}
        <aside className="w-80 border-r border-slate-800 bg-slate-900/40 flex flex-col">
          <div className="p-4 border-b border-slate-800 space-y-3">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-400 font-mono">Resume Browser</h2>
            
            {/* Search box */}
            <input
              type="text"
              placeholder="Search resumes..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-lg text-sm text-slate-200 focus:outline-none focus:border-amber-500/50"
            />

            {/* Folder Filter */}
            <div className="grid grid-cols-3 gap-1 bg-slate-950 p-1 border border-slate-800 rounded-lg text-xs font-mono">
              {["ALL", "Resumes_PDF", "Resumes_PDF_Dataset"].map((dir) => (
                <button
                  key={dir}
                  onClick={() => setDirectoryFilter(dir)}
                  className={`py-1 rounded text-center truncate ${
                    directoryFilter === dir
                      ? "bg-slate-850 text-amber-400 font-bold border border-slate-700"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {dir === "ALL" ? "All" : dir === "Resumes_PDF" ? "Apparel" : "Dataset"}
                </button>
              ))}
            </div>

            {/* Category Filter */}
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="w-full px-3 py-1.5 bg-slate-950 border border-slate-800 rounded-lg text-xs text-slate-300 focus:outline-none focus:border-amber-500/50"
            >
              <option value="ALL">All Categories</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>

            {/* Preprocessed Only Toggle */}
            <label className="flex items-center gap-2 text-xs text-slate-400 cursor-pointer select-none pt-1">
              <input
                type="checkbox"
                checked={onlyPreprocessed}
                onChange={(e) => setOnlyPreprocessed(e.target.checked)}
                className="rounded border-slate-800 bg-slate-950 text-amber-500 focus:ring-0 focus:ring-offset-0"
              />
              <span>⚡ Preprocessed Only</span>
            </label>
          </div>

          {/* List of resumes */}
          <div className="flex-1 overflow-y-auto divide-y divide-slate-900">
            {loadingResumes ? (
              <div className="p-6 text-center text-slate-500 font-mono text-sm">Scanning directory...</div>
            ) : filteredResumes.length === 0 ? (
              <div className="p-6 text-center text-slate-500 font-mono text-sm">No resumes found</div>
            ) : (
              paginatedResumes.map((r) => {
                const isSelected = selectedResume?.resume_id === r.resume_id;
                return (
                  <div
                    key={r.resume_id}
                    onClick={() => selectResume(r)}
                    className={`p-3.5 cursor-pointer transition flex flex-col gap-1.5 ${
                      isSelected
                        ? "bg-amber-500/5 border-l-2 border-amber-500"
                        : "hover:bg-slate-900/60 border-l-2 border-transparent"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span
                        className={`text-xs font-semibold truncate ${
                          isSelected ? "text-amber-300 font-bold" : "text-slate-200"
                        }`}
                        title={r.filename}
                      >
                        {r.filename}
                      </span>
                      {r.labeled_count > 0 ? (
                        <span className="text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-1.5 py-0.5 rounded font-mono">
                          {r.labeled_count} labels
                        </span>
                      ) : (
                        <span className="text-[10px] bg-slate-800 text-slate-500 px-1.5 py-0.5 rounded font-mono">
                          unlabeled
                        </span>
                      )}
                    </div>

                    <div className="flex justify-between items-center text-[10px] font-mono text-slate-500">
                      <span>{r.category}</span>
                      <span>{(r.file_size_bytes / 1024).toFixed(0)} KB</span>
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Pagination Controls */}
          {filteredResumes.length > PAGE_SIZE && (
            <div className="p-3 border-t border-slate-800 bg-slate-900/25 flex items-center justify-between text-xs font-mono">
              <button
                disabled={page === 0}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                className="px-2.5 py-1 bg-slate-950 border border-slate-800 rounded hover:bg-slate-900 disabled:opacity-40 disabled:hover:bg-slate-950 text-slate-300 transition"
              >
                ◀ Prev
              </button>
              <span className="text-slate-400">
                {page * PAGE_SIZE + 1}-{Math.min((page + 1) * PAGE_SIZE, filteredResumes.length)} of {filteredResumes.length}
              </span>
              <button
                disabled={(page + 1) * PAGE_SIZE >= filteredResumes.length}
                onClick={() => setPage((p) => p + 1)}
                className="px-2.5 py-1 bg-slate-950 border border-slate-800 rounded hover:bg-slate-900 disabled:opacity-40 disabled:hover:bg-slate-950 text-slate-300 transition"
              >
                Next ▶
              </button>
            </div>
          )}
        </aside>

        {/* Center Panel: PDF Viewer and overlays */}
        <main className="flex-1 bg-slate-900/20 flex flex-col overflow-hidden relative">
          {/* Toolbar: filename + save/clear actions + zoom */}
          <div className="bg-slate-950 px-4 py-2 border-b border-slate-800 flex items-center gap-3">
            {/* Filename */}
            <div className="flex-1 min-w-0 flex items-center gap-2">
              <span className="text-xs font-mono text-slate-400 truncate">
                {selectedResume ? selectedResume.filename : "No resume selected"}
              </span>
              {hasUnsavedChanges && (
                <span className="flex-shrink-0 text-[10px] font-bold text-amber-400 bg-amber-400/10 border border-amber-400/30 px-1.5 py-0.5 rounded font-mono animate-pulse">
                  ● UNSAVED
                </span>
              )}
            </div>

            {/* Save / Clear actions */}
            {selectedResume && (
              <div className="flex items-center gap-1.5 flex-shrink-0">
                <button
                  id="save-labels-btn"
                  onClick={saveAllLabels}
                  disabled={isSaving || !hasUnsavedChanges}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 disabled:hover:bg-emerald-600 rounded-lg text-white text-[11px] font-bold transition font-sans"
                >
                  {isSaving ? (
                    <svg className="animate-spin w-3 h-3" viewBox="0 0 24 24" fill="none">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z"/>
                    </svg>
                  ) : (
                    <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                    </svg>
                  )}
                  Save Labels
                </button>
                <button
                  id="clear-all-labels-btn"
                  onClick={() => setClearConfirmOpen(true)}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-rose-900/50 hover:bg-rose-800/60 border border-rose-700/40 rounded-lg text-rose-300 text-[11px] font-bold transition font-sans"
                >
                  <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                  </svg>
                  Clear PDF Labels
                </button>
              </div>
            )}

            {/* Zoom controls */}
            <div className="flex items-center gap-2 flex-shrink-0">
              <button onClick={() => setZoom(Math.max(0.8, zoom - 0.1))} className="w-7 h-7 bg-slate-800 hover:bg-slate-700 rounded text-slate-200 font-bold font-mono text-sm">-</button>
              <span className="text-xs font-mono px-1">{Math.round(zoom * 100)}%</span>
              <button onClick={() => setZoom(Math.min(2.5, zoom + 0.1))} className="w-7 h-7 bg-slate-800 hover:bg-slate-700 rounded text-slate-200 font-bold font-mono text-sm">+</button>
            </div>
          </div>

          {/* Style rule to disable hover and click pointer-events on overlays during active dragging */}
          <style>{`
            .dragging-active .block-overlay {
              pointer-events: none !important;
            }
          `}</style>

          {/* PDF Pages Viewer Canvas */}
          <div className="flex-1 overflow-auto p-8 flex flex-col items-center gap-8 bg-slate-950/40">
            {loadingBlocks ? (
              <div className="flex flex-col items-center justify-center h-full gap-4 text-slate-400 font-mono">
                <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-amber-500"></div>
                <span>Extracting resume layout blocks...</span>
              </div>
            ) : error ? (
              <div className="text-center text-red-400 max-w-md p-6 border border-red-500/20 bg-red-500/5 rounded-xl">
                <span className="text-lg font-semibold block mb-2">Extraction Error</span>
                <p className="text-sm text-red-300/80 font-mono">{error}</p>
              </div>
            ) : !selectedResume ? (
              <div className="flex flex-col items-center justify-center h-full text-slate-500 font-mono gap-2">
                <span className="text-3xl">🗂️</span>
                <span>Select a resume from the list to begin labeling</span>
              </div>
            ) : (
              pages.map((page) => {
                const rendered = renderedPagesMap.get(page.page_index);
                const pageBlocks = blocks.filter((b) => b.page_index === page.page_index);

                return (
                  <VirtualizedPage
                    key={page.page_index}
                    page={page}
                    zoom={zoom}
                    rendered={rendered}
                    pageBlocks={pageBlocks}
                    labels={labels}
                    selectedBlockId={selectedBlockId}
                    setSelectedBlockId={setSelectedBlockId}
                    onPageMouseDown={handlePageMouseDown}
                    activePopupBlockIds={sectionPopup?.blockIds}
                    selectedHeadingBlockId={selectedHeadingBlockId}
                    setSelectedHeadingBlockId={setSelectedHeadingBlockId}
                    activePopupBoxCoords={sectionPopup?.boxCoords}
                    activePopupPageIndex={sectionPopup?.pageIndex}
                    onSaveSectionBulk={saveSectionBulk}
                    setSectionPopup={setSectionPopup}
                  />
                );
              })
            )}
          </div>
        </main>

        {/* Right Panel: Block Inspector */}
        <aside className="w-96 border-l border-slate-800 bg-slate-900/40 flex flex-col overflow-hidden">
          {/* Header */}
          <div className="p-4 border-b border-slate-800">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-400 font-mono">Block Inspector</h2>
          </div>

          {/* Inspector Content */}
          {selectedBlock ? (
            <div className="flex-1 flex flex-col overflow-hidden">
              {/* Text Preview Box */}
              <div className="p-4 border-b border-slate-800 bg-slate-950 flex-shrink-0">
                <span className="text-[10px] font-mono text-slate-500 uppercase tracking-widest block mb-2">Block Text</span>
                <div className="p-3 bg-slate-900 border border-slate-800 rounded-lg text-sm text-slate-200 overflow-y-auto max-h-40 font-mono whitespace-pre-wrap select-text">
                  {selectedBlock.text}
                </div>
              </div>

              {/* Action Buttons */}
              <div className="p-4 border-b border-slate-800 flex-shrink-0 space-y-3">
                <div className="grid grid-cols-2 gap-2 text-xs font-mono">
                  <div className="bg-slate-950 p-2 border border-slate-800 rounded-lg">
                    <span className="text-[10px] text-slate-500 block">Section Type</span>
                    <span className="font-bold text-slate-300 truncate block">
                      {labels[selectedBlock.block_id]?.section_type || "None"}
                    </span>
                  </div>
                  <div className="bg-slate-950 p-2 border border-slate-800 rounded-lg">
                    <span className="text-[10px] text-slate-500 block">Role</span>
                    <span className="font-bold text-slate-300 truncate block">
                      {labels[selectedBlock.block_id]?.role || "Unassigned"}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-1">
                  <button
                    onClick={() => saveRole(selectedBlock.block_id, "HEADING")}
                    className={`py-2 px-1 rounded-lg text-[11px] font-bold tracking-tight transition border font-sans ${
                      labels[selectedBlock.block_id]?.role === "HEADING"
                        ? "bg-emerald-600 text-white border-emerald-500 shadow-lg shadow-emerald-500/20"
                        : "bg-slate-900 border-slate-800 text-emerald-400 hover:bg-slate-800 hover:border-slate-700"
                    }`}
                  >
                    HEADING <kbd className="text-[8px] bg-slate-950 px-0.5 py-0.5 border border-slate-800 rounded block mt-0.5 mx-auto w-fit">H</kbd>
                  </button>

                  <button
                    onClick={() => saveRole(selectedBlock.block_id, "SUB_HEADING")}
                    className={`py-2 px-1 rounded-lg text-[11px] font-bold tracking-tight transition border font-sans ${
                      labels[selectedBlock.block_id]?.role === "SUB_HEADING"
                        ? "bg-sky-600 text-white border-sky-500 shadow-lg shadow-sky-500/20"
                        : "bg-slate-900 border-slate-800 text-sky-400 hover:bg-slate-800 hover:border-slate-700"
                    }`}
                  >
                    SUBHEAD <kbd className="text-[8px] bg-slate-950 px-0.5 py-0.5 border border-slate-800 rounded block mt-0.5 mx-auto w-fit">S</kbd>
                  </button>
                  
                  <button
                    onClick={() => saveRole(selectedBlock.block_id, null)}
                    className={`py-2 px-1 rounded-lg text-[11px] font-bold tracking-tight transition border font-sans ${
                      !labels[selectedBlock.block_id]?.role
                        ? "bg-slate-700 text-slate-100 border-slate-650"
                        : "bg-slate-900 border-slate-800 text-slate-400 hover:bg-slate-800 hover:border-slate-700"
                    }`}
                  >
                    CLEAR <kbd className="text-[8px] bg-slate-950 px-0.5 py-0.5 border border-slate-800 rounded block mt-0.5 mx-auto w-fit">U</kbd>
                  </button>
                </div>

                <div className="space-y-1">
                  <span className="text-[10px] font-mono text-slate-500 uppercase tracking-widest block">Assign Section</span>
                  <select
                    value={labels[selectedBlock.block_id]?.section_type || "NONE"}
                    onChange={(e) => {
                      const val = e.target.value === "NONE" ? null : e.target.value;
                      saveSectionBulk([selectedBlock.block_id], val);
                    }}
                    className="w-full px-2 py-1.5 bg-slate-950 border border-slate-800 rounded-lg text-xs text-slate-300 focus:outline-none focus:border-amber-500/50 font-mono"
                  >
                    <option value="NONE">No Section (Clear)</option>
                    <option value="EDUCATION">🎓 Education</option>
                    <option value="EXPERIENCE">💼 Experience</option>
                    <option value="SKILLS">🛠️ Skills</option>
                    <option value="PERSONAL_DETAILS">👤 Personal Details</option>
                    <option value="MISCELLANEOUS">📌 Miscellaneous</option>
                  </select>
                </div>
              </div>

              {/* Feature Parameters Table */}
              <div className="flex-1 overflow-y-auto p-4 space-y-4">
                <span className="text-[10px] font-mono text-slate-500 uppercase tracking-widest block">Extracted Features</span>
                
                {/* Feature Category: Typography */}
                <div className="space-y-1.5">
                  <h3 className="text-[11px] font-bold text-amber-500 font-mono uppercase tracking-wider">1. Typography</h3>
                  <div className="bg-slate-950/80 rounded-lg border border-slate-900 p-2 divide-y divide-slate-900 font-mono text-[11px]">
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">font_size</span>
                      <span className="text-slate-200">{selectedBlock.features.font_size.toFixed(1)}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">font_size_percentile</span>
                      <span className="text-slate-200">{(selectedBlock.features.font_size_percentile * 100).toFixed(0)}%</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">is_bold</span>
                      <span className="text-slate-200">{selectedBlock.features.is_bold}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">is_italic</span>
                      <span className="text-slate-200">{selectedBlock.features.is_italic}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">caps_ratio</span>
                      <span className="text-slate-200">{(selectedBlock.features.caps_ratio * 100).toFixed(0)}%</span>
                    </div>
                  </div>
                </div>

                {/* Feature Category: Shape */}
                <div className="space-y-1.5">
                  <h3 className="text-[11px] font-bold text-amber-500 font-mono uppercase tracking-wider">2. Text Shape</h3>
                  <div className="bg-slate-950/80 rounded-lg border border-slate-900 p-2 divide-y divide-slate-900 font-mono text-[11px]">
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">word_count</span>
                      <span className="text-slate-200">{selectedBlock.features.word_count}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">line_count</span>
                      <span className="text-slate-200">{selectedBlock.features.line_count}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">char_count</span>
                      <span className="text-slate-200">{selectedBlock.features.char_count}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">contains_colon</span>
                      <span className="text-slate-200">{selectedBlock.features.contains_colon}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">contains_date</span>
                      <span className="text-slate-200">{selectedBlock.features.contains_date}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">contains_bullet</span>
                      <span className="text-slate-200">{selectedBlock.features.contains_bullet}</span>
                    </div>
                  </div>
                </div>

                {/* Feature Category: Geometry */}
                <div className="space-y-1.5">
                  <h3 className="text-[11px] font-bold text-amber-500 font-mono uppercase tracking-wider">3. Geometry</h3>
                  <div className="bg-slate-950/80 rounded-lg border border-slate-900 p-2 divide-y divide-slate-900 font-mono text-[11px]">
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">x0 / y0</span>
                      <span className="text-slate-200">{selectedBlock.features.x0.toFixed(0)}, {selectedBlock.features.y0.toFixed(0)}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">width / height</span>
                      <span className="text-slate-200">{selectedBlock.features.width.toFixed(0)} x {selectedBlock.features.height.toFixed(0)}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">gap_above</span>
                      <span className="text-slate-200">{selectedBlock.features.gap_above.toFixed(1)}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">gap_below</span>
                      <span className="text-slate-200">{selectedBlock.features.gap_below.toFixed(1)}</span>
                    </div>
                  </div>
                </div>

                {/* Feature Category: Neighbors */}
                <div className="space-y-1.5">
                  <h3 className="text-[11px] font-bold text-amber-500 font-mono uppercase tracking-wider">4. Neighbors</h3>
                  <div className="bg-slate-950/80 rounded-lg border border-slate-900 p-2 divide-y divide-slate-900 font-mono text-[11px]">
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">prev_font_size</span>
                      <span className="text-slate-200">{selectedBlock.features.prev_font_size.toFixed(1)}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">prev_word_count</span>
                      <span className="text-slate-200">{selectedBlock.features.prev_word_count}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">prev_block_has_bullet</span>
                      <span className="text-slate-200">{selectedBlock.features.prev_block_has_bullet}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">next_font_size</span>
                      <span className="text-slate-200">{selectedBlock.features.next_font_size.toFixed(1)}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">next_word_count</span>
                      <span className="text-slate-200">{selectedBlock.features.next_word_count}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">next_line_count</span>
                      <span className="text-slate-200">{selectedBlock.features.next_line_count}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">next_gap</span>
                      <span className="text-slate-200">{selectedBlock.features.next_gap.toFixed(1)}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">next_block_has_bullet</span>
                      <span className="text-slate-200">{selectedBlock.features.next_block_has_bullet}</span>
                    </div>
                  </div>
                </div>

                {/* Feature Category: Transitions */}
                <div className="space-y-1.5">
                  <h3 className="text-[11px] font-bold text-amber-500 font-mono uppercase tracking-wider">5. Transitions</h3>
                  <div className="bg-slate-950/80 rounded-lg border border-slate-900 p-2 divide-y divide-slate-900 font-mono text-[11px]">
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">font_size_change</span>
                      <span className={`text-slate-200 ${
                        selectedBlock.features.font_size_change > 0
                          ? "text-emerald-400"
                          : selectedBlock.features.font_size_change < 0
                          ? "text-rose-400"
                          : ""
                      }`}>
                        {selectedBlock.features.font_size_change > 0 ? "+" : ""}
                        {selectedBlock.features.font_size_change.toFixed(1)}
                      </span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">indent_change</span>
                      <span className="text-slate-200">{selectedBlock.features.indent_change.toFixed(1)}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-slate-400">alignment_change</span>
                      <span className="text-slate-200">{selectedBlock.features.alignment_change}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="flex-1 flex flex-col items-center justify-center p-6 text-slate-500 font-mono text-xs text-center gap-2">
              <span>🖱️</span>
              <span>Click a layout block on the page or press ArrowUp/ArrowDown to select a block and inspect features</span>
            </div>
          )}
        </aside>
      </div>

      {sectionPopup && (
        <div
          className="fixed bg-slate-900/95 border border-slate-850 p-3 rounded-xl shadow-2xl z-50 flex flex-col gap-3 min-w-[280px] max-w-[320px] backdrop-blur font-mono text-xs"
          style={{ 
            left: sectionPopup.x,
            ...(sectionPopup.placement === 'above' 
              ? { bottom: sectionPopup.y, top: 'auto' } 
              : { top: sectionPopup.y, bottom: 'auto' }),
            maxHeight: `calc(100vh - ${sectionPopup.y + 20}px)`,
            overflowY: 'auto'
          }}
        >
          <div className="flex flex-col gap-1 border-b border-slate-800 pb-2">
            <span className="text-[10px] font-bold text-slate-400 uppercase">
              📂 Section Box ({sectionPopup.blockIds.length} blocks)
            </span>
            {selectedHeadingBlockId ? (
              <div className="mt-1 p-1.5 bg-emerald-950/40 border border-emerald-900/50 rounded text-emerald-300 text-[10px] font-sans">
                <div className="font-bold flex justify-between items-center">
                  <span>Selected Heading:</span>
                </div>
                <div className="mt-0.5 italic line-clamp-2">
                  &quot;{blocks.find(b => b.block_id === selectedHeadingBlockId)?.text}&quot;
                </div>
                {/* Confirm save selected heading */}
                <button
                  onClick={async () => {
                    const headingBlock = blocks.find(b => b.block_id === selectedHeadingBlockId);
                    if (headingBlock && sectionPopup) {
                      await saveSectionBulk(
                        sectionPopup.blockIds,
                        headingBlock.text.trim(),
                        sectionPopup.boxCoords,
                        selectedHeadingBlockId
                      );
                      setSectionPopup(null);
                      setSelectedHeadingBlockId(null);
                    }
                  }}
                  className="mt-1.5 w-full py-1.5 bg-emerald-600 hover:bg-emerald-500 rounded text-white text-[10px] font-bold font-sans transition"
                >
                  ✓ Save as Section Heading <kbd className="text-[8px] bg-emerald-800 px-1 rounded ml-1">H</kbd>
                </button>
              </div>
            ) : (
              <span className="text-[9px] text-emerald-400 animate-pulse mt-0.5 font-sans">
                👉 Click a text block inside the box to select it as the heading.
              </span>
            )}
          </div>

          {/* Predefined Categories */}
          <div className="flex flex-col gap-1">
            <span className="text-[9px] font-bold text-slate-500 uppercase px-1">
              Fallback Predefined Options:
            </span>
            <div className="grid grid-cols-1 gap-1">
              {[
                { id: "EDUCATION", label: "🎓 Education" },
                { id: "EXPERIENCE", label: "💼 Experience" },
                { id: "SKILLS", label: "🛠️ Skills" },
                { id: "PERSONAL_DETAILS", label: "👤 Personal Details" },
                { id: "MISCELLANEOUS", label: "📌 Miscellaneous" },
              ].map((sec) => (
                <button
                  key={sec.id}
                  onClick={() => {
                    saveSectionBulk(sectionPopup.blockIds, sec.id, sectionPopup.boxCoords);
                    setSectionPopup(null);
                    setSelectedHeadingBlockId(null);
                    setCustomHeading("");
                  }}
                  className="w-full text-left px-2.5 py-1.5 hover:bg-slate-800 rounded text-slate-300 transition border border-transparent hover:border-slate-700 bg-slate-950/40"
                >
                  {sec.label}
                </button>
              ))}
            </div>
          </div>

          {/* Manual Input Fallback */}
          <div className="flex flex-col gap-1.5 border-t border-slate-800/60 pt-2">
            <span className="text-[9px] font-bold text-slate-500 uppercase px-1">
              Or Write Custom Heading Name:
            </span>
            <div className="flex gap-1.5">
              <input
                type="text"
                value={customHeading}
                onChange={(e) => setCustomHeading(e.target.value)}
                placeholder="Type custom heading..."
                className="flex-1 bg-slate-950 border border-slate-800 rounded px-2 py-1 text-slate-200 text-xs focus:outline-none focus:border-violet-500/80"
                onKeyDown={(e) => {
                  if (e.key === "Enter" && customHeading.trim()) {
                    saveSectionBulk(sectionPopup.blockIds, customHeading.trim(), sectionPopup.boxCoords);
                    setSectionPopup(null);
                    setSelectedHeadingBlockId(null);
                    setCustomHeading("");
                  }
                }}
              />
              <button
                disabled={!customHeading.trim()}
                onClick={() => {
                  saveSectionBulk(sectionPopup.blockIds, customHeading.trim(), sectionPopup.boxCoords);
                  setSectionPopup(null);
                  setSelectedHeadingBlockId(null);
                  setCustomHeading("");
                }}
                className="px-2.5 py-1 bg-violet-600 hover:bg-violet-500 disabled:opacity-40 disabled:hover:bg-violet-600 rounded text-white font-bold transition text-[11px]"
              >
                Save
              </button>
            </div>
          </div>

          <div className="flex justify-between gap-2 border-t border-slate-800/60 pt-2 mt-1">
            <button
              onClick={() => {
                saveSectionBulk(sectionPopup.blockIds, null);
                setSectionPopup(null);
                setSelectedHeadingBlockId(null);
                setCustomHeading("");
              }}
              className="px-2.5 py-1 hover:bg-rose-950/40 text-rose-400 rounded transition border border-rose-900/30 text-[10px]"
            >
              Clear Section
            </button>
            <button
              onClick={() => {
                setSectionPopup(null);
                setSelectedHeadingBlockId(null);
                setCustomHeading("");
              }}
              className="px-2.5 py-1 hover:bg-slate-800/50 text-slate-500 rounded transition text-[10px]"
            >
              Cancel
            </button>
          </div>
        </div>
      )}
      {/* ── Unsaved Changes Guard Dialog ─────────────────────── */}
      {unsavedDialog && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/70 backdrop-blur-sm">
          <div className="bg-slate-900 border border-slate-700 rounded-2xl shadow-2xl p-6 max-w-md w-full mx-4 flex flex-col gap-4">
            <div className="flex items-start gap-3">
              <span className="text-2xl flex-shrink-0">⚠️</span>
              <div>
                <h2 className="text-base font-bold text-white">You have unsaved labels</h2>
                <p className="text-sm text-slate-400 mt-1">
                  Your changes to <span className="text-amber-300 font-semibold">{selectedResume?.filename}</span> have not been saved.
                  What would you like to do?
                </p>
              </div>
            </div>
            <div className="flex flex-col gap-2">
              <button
                id="unsaved-save-continue-btn"
                onClick={async () => {
                  await saveAllLabels();
                  const pending = unsavedDialog.pendingResume;
                  setUnsavedDialog(null);
                  loadResume(pending);
                }}
                className="w-full py-2.5 bg-emerald-600 hover:bg-emerald-500 rounded-xl text-white font-bold text-sm transition"
              >
                Save and Continue
              </button>
              <button
                id="unsaved-continue-btn"
                onClick={() => {
                  const pending = unsavedDialog.pendingResume;
                  setUnsavedDialog(null);
                  loadResume(pending);
                }}
                className="w-full py-2.5 bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded-xl text-slate-300 font-semibold text-sm transition"
              >
                Continue Without Saving
              </button>
              <button
                id="unsaved-cancel-btn"
                onClick={() => setUnsavedDialog(null)}
                className="w-full py-2 text-slate-500 hover:text-slate-300 text-sm transition"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── Clear All Labels Confirmation Dialog ─────────────── */}
      {clearConfirmOpen && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/70 backdrop-blur-sm">
          <div className="bg-slate-900 border border-rose-800/50 rounded-2xl shadow-2xl p-6 max-w-sm w-full mx-4 flex flex-col gap-4">
            <div className="flex items-start gap-3">
              <span className="text-2xl flex-shrink-0">🗑️</span>
              <div>
                <h2 className="text-base font-bold text-white">Clear all labels?</h2>
                <p className="text-sm text-slate-400 mt-1">
                  This will permanently remove all <span className="text-rose-300 font-semibold">{Object.keys(labels).length} label records</span> for <span className="font-semibold text-slate-200">{selectedResume?.filename}</span>. This cannot be undone.
                </p>
              </div>
            </div>
            <div className="flex gap-2">
              <button
                id="clear-confirm-btn"
                onClick={clearAllLabels}
                className="flex-1 py-2.5 bg-rose-600 hover:bg-rose-500 rounded-xl text-white font-bold text-sm transition"
              >
                Yes, Clear All
              </button>
              <button
                id="clear-cancel-btn"
                onClick={() => setClearConfirmOpen(false)}
                className="flex-1 py-2.5 bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded-xl text-slate-300 font-semibold text-sm transition"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
