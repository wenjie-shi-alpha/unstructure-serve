"""Local compatibility API. No upload to external services without explicit opt-in."""
import os
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI, UploadFile, HTTPException, Header, Depends
from src.config import config
from src.models.models import ResponseWithPageNum
from src.services import mineru_service, mineru_sci_service
from src.services.ppt_service import unstructure_ppt


def authorize(authorization: str = Header(default="")):
    token = os.getenv("FASTAPI_BEARER_TOKEN", "")
    if not token or not secrets.compare_digest(
        authorization.encode(), ("Bearer " + token).encode()
    ):
        raise HTTPException(401, "Unauthorized")


app = FastAPI(title="Document compatibility lab", dependencies=[Depends(authorize)])


@app.get("/health")
def health():
    return {"status": "healthy"}


def require_external():
    if os.getenv("ENABLE_EXTERNAL_SERVICES") != "1":
        raise HTTPException(403, "External processing disabled")


def run(file, suffix, operation):
    if not (file.filename or "").lower().endswith(suffix):
        raise HTTPException(415, "Incorrect file type")
    with TemporaryDirectory() as directory:
        path = Path(directory) / ("upload" + suffix)
        size = 0
        with path.open("wb") as output:
            while chunk := file.file.read(1024 * 256):
                size += len(chunk)
                if size > 32 * 1024 * 1024:
                    raise HTTPException(413, "File exceeds 32 MiB")
                output.write(chunk)
        if not size:
            raise HTTPException(400, "Empty upload")
        try:
            return operation(str(path))
        except (ValueError, OSError, RuntimeError) as error:
            raise HTTPException(422, "Cannot process document") from error


@app.post("/mineru")
@app.post("/pdf")
def pdf(file: UploadFile):
    return run(file, ".pdf", mineru_service.mineru_service)


@app.post("/mineru_sci")
def scientific(file: UploadFile):
    return run(file, ".pdf", mineru_sci_service.mineru_service)


@app.post("/ppt")
def slides(file: UploadFile):
    return run(file, ".pptx", lambda p: ResponseWithPageNum.from_result(unstructure_ppt(p)))


@app.post("/mineru_with_images")
def figures(file: UploadFile):
    require_external()
    from src.services.mineru_with_images_service import mineru_service as enhanced
    return run(file, ".pdf", enhanced)


@app.post("/omniai")
def transcribe(file: UploadFile):
    require_external()
    from src.services.omniai_service import omniai_service
    return run(file, ".pdf", omniai_service)


@app.post("/archive")
def archive(file: UploadFile):
    require_external()
    import uuid
    from src.services import minio_storage as storage

    def save(path):
        endpoint, secure = storage.parse_minio_endpoint(os.environ["MINIO_ENDPOINT"])
        cfg = storage.MinioConfig(
            endpoint, os.environ["MINIO_ACCESS_KEY"], os.environ["MINIO_SECRET_KEY"],
            os.environ["MINIO_BUCKET"], secure,
        )
        payload = mineru_service.mineru_service(path).model_dump()["result"]
        client = storage.create_client(cfg)
        storage.ensure_bucket(client, cfg.bucket)
        return storage.upload_pdf_bundle(
            client, cfg=cfg, prefix=uuid.uuid4().hex, pdf_path=path, parsed_payload=payload
        )
    return run(file, ".pdf", save)


@app.post("/index")
def index(file: UploadFile):
    require_external()
    from src.services import weaviate_service as store

    def insert(path):
        payload = mineru_service.mineru_service(path).result
        name = os.getenv("WEAVIATE_COLLECTION", "Documents")
        store.create_collection_if_not_exists(name)
        return store.insert_text_chunks(name, [(r.text, r.page_number) for r in payload], file.filename)
    return run(file, ".pdf", insert)
