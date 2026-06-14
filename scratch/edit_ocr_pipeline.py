from pathlib import Path

# 1. Update backend/extraction/surya_ocr_extractor.py
extractor_path = Path("/home/dheeraj/resume-section-classification/backend/extraction/surya_ocr_extractor.py")
content = extractor_path.read_text(encoding="utf-8")

old_extract_pages = """    def extract_pages(
        self,
        doc: fitz.Document,
        page_indices: List[int],
        resume_id: str,
    ) -> List[TextSpan]:"""

new_extract_pages = """    def extract_pages(
        self,
        doc: fitz.Document,
        page_indices: List[int],
        resume_id: str,
    ) -> List[TextSpan]:
        # Report progress if in a background job
        from backend.workers.manager import current_job
        job = current_job.get()
        if job and page_indices:
            current_page_idx = page_indices[0]
            pct = 10.0 + (current_page_idx / len(doc)) * 80.0
            job.progress = pct
            job.progress_message = f"Running Surya OCR on page {current_page_idx + 1} of {len(doc)}" """

if old_extract_pages in content and "current_job" not in content:
    content = content.replace(old_extract_pages, new_extract_pages)
    extractor_path.write_text(content, encoding="utf-8")
    print("Successfully updated surya_ocr_extractor.py")
else:
    print("surya_ocr_extractor.py already updated or target not found")


# 2. Update backend/core/extraction/pdf.py
pdf_path = Path("/home/dheeraj/resume-section-classification/backend/core/extraction/pdf.py")
content = pdf_path.read_text(encoding="utf-8")

old_pdf_loop = """    for page in pdf:
        reject_rotation(page.rotation, page_index=page.number)
        page_profile = text_profile.pages[page.number]"""

new_pdf_loop = """    for page in pdf:
        reject_rotation(page.rotation, page_index=page.number)
        page_profile = text_profile.pages[page.number]
        
        # Report progress
        from backend.workers.manager import current_job
        job = current_job.get()
        if job:
            pct = 10.0 + (page.number / len(pdf)) * 80.0
            job.progress = pct
            job.progress_message = f"Extracting text on page {page.number + 1} of {len(pdf)}" """

if old_pdf_loop in content and "current_job" not in content:
    content = content.replace(old_pdf_loop, new_pdf_loop)
    pdf_path.write_text(content, encoding="utf-8")
    print("Successfully updated pdf.py")
else:
    print("pdf.py already updated or target not found")


# 3. Update backend/services/pipeline.py
pipeline_path = Path("/home/dheeraj/resume-section-classification/backend/services/pipeline.py")
content = pipeline_path.read_text(encoding="utf-8")

old_pipeline_run = """    async def run(self, document: Document, context: PipelineContext | None = None) -> PipelineResult:
        runtime_context = context or PipelineContext(
            run_id=document.document_id,
            parser_version=document.parser_version or PARSER_VERSION,
            storage_root=self._storage_root(),
        )
        current = document
        for stage in self.stages:
            current = await stage.run(current, runtime_context)"""

new_pipeline_run = """    async def run(self, document: Document, context: PipelineContext | None = None) -> PipelineResult:
        runtime_context = context or PipelineContext(
            run_id=document.document_id,
            parser_version=document.parser_version or PARSER_VERSION,
            storage_root=self._storage_root(),
        )
        current = document
        
        from backend.workers.manager import current_job
        job = current_job.get()
        
        for idx, stage in enumerate(self.stages):
            if job:
                pct = 85.0 + (idx / len(self.stages)) * 13.0
                job.progress = pct
                job.progress_message = f"Running stage: {stage.__class__.__name__}"
            current = await stage.run(current, runtime_context)"""

if old_pipeline_run in content and "current_job" not in content:
    content = content.replace(old_pipeline_run, new_pipeline_run)
    pipeline_path.write_text(content, encoding="utf-8")
    print("Successfully updated pipeline.py")
else:
    print("pipeline.py already updated or target not found")


# 4. Update backend/services/orchestration.py
orchestrator_path = Path("/home/dheeraj/resume-section-classification/backend/services/orchestration.py")
content = orchestrator_path.read_text(encoding="utf-8")

old_orch_run = """    async def run(self, source_path: Path, *, context: PipelineContext | None = None) -> PipelineExecution:
        extraction = PdfExtractionPipeline(
            store=self.store,
            render_page_images_enabled=self.render_page_images_enabled,
            image_scale=self.image_scale,
        )"""

new_orch_run = """    async def run(self, source_path: Path, *, context: PipelineContext | None = None) -> PipelineExecution:
        from backend.workers.manager import current_job
        job = current_job.get()
        if job:
            job.progress = 5.0
            job.progress_message = "Starting document extraction..."

        extraction = PdfExtractionPipeline(
            store=self.store,
            render_page_images_enabled=self.render_page_images_enabled,
            image_scale=self.image_scale,
        )"""

if old_orch_run in content and "current_job" not in content:
    content = content.replace(old_orch_run, new_orch_run)
    orchestrator_path.write_text(content, encoding="utf-8")
    print("Successfully updated orchestration.py")
else:
    print("orchestration.py already updated or target not found")
