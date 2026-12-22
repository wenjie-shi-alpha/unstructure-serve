"""Optional page-level transcription using the configured vision adapter."""
from tempfile import TemporaryDirectory
from pathlib import Path
from src.models.models import ResponseWithPageNum
from src.services.minio_storage import iter_pdf_page_jpegs
from src.services.vision_service import vision_completion
import pymupdf


def omniai_service(file_path):
    with pymupdf.open(file_path) as doc:
        if not doc.is_pdf or doc.needs_pass or not 0 < len(doc) <= 250:
            raise ValueError("Unsupported PDF")
    result = []
    with TemporaryDirectory() as directory:
        image = Path(directory) / "page.jpg"
        for page, jpeg in iter_pdf_page_jpegs(file_path, dpi=110):
            image.write_bytes(jpeg)
            text = vision_completion(str(image), "Transcribe visible text in reading order.")
            result.append((text, page))
    return ResponseWithPageNum.from_result(result)
