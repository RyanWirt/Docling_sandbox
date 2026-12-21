import os
import tempfile
from pathlib import Path
from threading import Lock

from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from elasticsearch import Elasticsearch
from fastapi import FastAPI, File, HTTPException, UploadFile

MAX_PDF_BYTES = 25 * 1024 * 1024
INDEX = "documents"

pipeline_options = PdfPipelineOptions()
pipeline_options.do_ocr = False
pipeline_options.do_table_structure = False
pipeline_options.accelerator_options = AcceleratorOptions(
    num_threads=4, device=AcceleratorDevice.CPU
)
converter = DocumentConverter(
    format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)}
)
converter_lock = Lock()
elasticsearch = Elasticsearch(os.getenv("ELASTICSEARCH_URL", "http://localhost:9200"))
app = FastAPI(title="Docling PDF ingestion")


@app.post("/documents", status_code=201)
def add_document(file: UploadFile = File(...)):
    try:
        filename = Path((file.filename or "").replace("\\", "/")).name
        if not filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="A PDF file is required")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "upload.pdf"
            size = 0
            with path.open("wb") as target:
                while chunk := file.file.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_PDF_BYTES:
                        raise HTTPException(status_code=413, detail="PDF exceeds 25 MiB")
                    target.write(chunk)
            try:
                with converter_lock:
                    content = converter.convert(path).document.export_to_markdown()
            except Exception as exc:
                raise HTTPException(status_code=422, detail="Unable to convert PDF") from exc

        try:
            result = elasticsearch.index(
                index=INDEX,
                document={"filename": filename, "content": content},
                refresh="wait_for",
            )
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Elasticsearch indexing failed") from exc
        return {"index": INDEX, "id": result["_id"], "filename": filename}
    finally:
        file.file.close()
