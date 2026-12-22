import io
import os
import unittest
from unittest.mock import Mock, patch
from tempfile import TemporaryDirectory
from pathlib import Path
import pymupdf
from fastapi.testclient import TestClient
from pptx import Presentation
from src.main import app
from src.services import minio_storage, weaviate_service
from src.services import mineru_with_images_service as images


class Compatibility(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, FASTAPI_BEARER_TOKEN="test-only", ENABLE_EXTERNAL_SERVICES="0")
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(app, headers={"Authorization": "Bearer test-only"})
        with pymupdf.open() as doc:
            doc.new_page().insert_text((64, 72), "First page")
            doc.new_page().insert_text((64, 72), "Second page")
            self.payload = {"file": ("example.pdf", doc.tobytes(), "application/pdf")}

    def test_pages(self):
        for path in ("/pdf", "/mineru", "/mineru_sci"):
            reply = self.client.post(path, files=self.payload)
            self.assertEqual(reply.status_code, 200, reply.text)
            self.assertEqual(reply.json()["result"], [
                {"page_number": 1, "text": "First page"},
                {"page_number": 2, "text": "Second page"},
            ])

    def test_access(self):
        self.assertEqual(TestClient(app).get("/health").status_code, 401)
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.post("/index", files=self.payload).status_code, 403)
        self.assertEqual(self.client.post("/ppt", files=self.payload).status_code, 415)
        self.assertEqual(self.client.post("/pdf", files={"file": ("bad.pdf", b"")}).status_code, 400)

    def test_ppt(self):
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[0])
        slide.shapes.title.text = "Slide A"
        buf = io.BytesIO()
        deck.save(buf)
        reply = self.client.post("/ppt", files={"file": ("a.pptx", buf.getvalue())})
        self.assertEqual(reply.json()["result"][0]["text"], "Slide A")

    def test_figure(self):
        from PIL import Image
        with TemporaryDirectory() as root, pymupdf.open() as doc:
            page = doc.new_page()
            page.insert_text((30, 60), "Before")
            buf = io.BytesIO()
            Image.new("RGB", (128, 128), "red").save(buf, "PNG")
            page.insert_image((30, 90, 158, 218), stream=buf.getvalue())
            page.insert_text((30, 260), "After")
            path = str(Path(root) / "figure.pdf")
            doc.save(path)
            with patch.object(images, "vision_completion", return_value="red square") as model:
                result = images.parse_with_images(path)
            self.assertIn("Before", model.call_args.args[1])
            self.assertIn("After", model.call_args.args[1])
            self.assertIn("red square", result[1]["text"])
            self.assertEqual(result[1]["page_number"], 1)

    def test_storage(self):
        self.assertEqual(minio_storage.parse_minio_endpoint("https://example.org:9000"),
                         ("example.org:9000", True))
        with self.assertRaises(ValueError):
            minio_storage.parse_minio_endpoint("https://host/bucket")
        client = Mock()
        client.collections.exists.return_value = False
        weaviate_service.create_collection_if_not_exists("Articles", client=client)
        self.assertIn("vectorizer_config", client.collections.create.call_args.kwargs)
        with TemporaryDirectory() as root:
            path = Path(root) / "a.pdf"
            path.write_bytes(self.payload["file"][1])
            pages = list(minio_storage.iter_pdf_page_jpegs(str(path), dpi=72))
            self.assertEqual([n for n, _ in pages], [1, 2])
            self.assertTrue(all(jpg.startswith(b"\xff\xd8") for _, jpg in pages))


if __name__ == "__main__":
    unittest.main()
