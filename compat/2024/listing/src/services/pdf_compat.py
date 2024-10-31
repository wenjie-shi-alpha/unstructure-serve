"""Compatibility adapter for the PDF listing. Uses PyMuPDF, not the GPU model SDK."""
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import pymupdf
from .pdf_blocks import parse_doc as extract


class MakeMode:
    MM_MD = "markdown"
    CONTENT_LIST = "content_list"


def read_fn(path):
    data = Path(path).read_bytes()
    if data.startswith(b"%PDF"):
        return data
    with pymupdf.open(stream=data, filetype=Path(path).suffix[1:]) as doc:
        return doc.convert_to_pdf()


def select_pdf_pages(data, start=0, end=None):
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        last = len(doc) - 1 if end is None else min(end, len(doc) - 1)
        if not 0 <= start <= last or last - start >= 250:
            raise ValueError("Invalid page range")
        if start or last + 1 < len(doc):
            doc.select(list(range(start, last + 1)))
            return doc.tobytes()
        return data


def prepare_env(root, name, mode):
    path = Path(root) / Path(name).name / Path(mode).name
    images = path / "images"
    images.mkdir(exist_ok=True, parents=True)
    return str(images), str(path)


class FileBasedDataWriter:
    def __init__(self, directory):
        self.directory = Path(directory)

    def write(self, name, data):
        (self.directory / Path(name).name).write_bytes(data)

    def write_string(self, name, text):
        self.write(name, text.encode("utf8"))


def _extract(data, table_enable=True):
    with TemporaryDirectory() as temp:
        pdf = Path(temp) / "input.pdf"
        pdf.write_bytes(data)
        items, _ = extract([pdf], temp)
        images = {}
        for item in items:
            name = item.get("img_path")
            if name:
                images[name] = (Path(temp) / name).read_bytes()
        if not table_enable:
            items = [item for item in items if item["type"] != "table"]
        return items, images


def pipeline_doc_analyze(documents, langs, *, parse_method, formula_enable, table_enable):
    if parse_method not in ("auto", "txt"):
        raise ValueError("This adapter supports PDF text layers only")
    pairs = [_extract(b, table_enable) for b in documents]
    return ([x[0] for x in pairs], [x[1] for x in pairs], documents,
            langs, [False] * len(documents))


def pipeline_result_to_middle_json(items, images, pdf, writer, lang, ocr, formula):
    for name, data in images.items():
        writer.write(name, data)
    return {"pdf_info": items}


def pipeline_union_make(items, mode, directory):
    result = []
    for obj in items:
        item = dict(obj)
        if item.get("img_path"):
            item["img_path"] = directory + "/" + item["img_path"]
        result.append(item)
    if mode == MakeMode.CONTENT_LIST:
        return result
    return "\n\n".join(
        "![](" + item["img_path"] + ")" if item.get("img_path")
        else item.get("text", item.get("table_body", "")) for item in result
    )


ocr_union_make = pipeline_union_make


def ocr_doc_analyze(data, *, language, dpi):
    """Run Tesseract through PyMuPDF without a remote inference server."""
    import os
    import re
    if not isinstance(dpi, int) or not 72 <= dpi <= 300:
        raise ValueError("Expected a resolution between 72 and 300 dpi")
    codes = [{"ch": "chi_sim", "en": "eng"}.get(code, code)
             for code in language.split("+")]
    if not all(re.fullmatch(r"[A-Za-z_]+", code) for code in codes):
        raise ValueError("Invalid OCR language")
    directory = os.getenv("TESSDATA_PREFIX")
    if not directory or not all((Path(directory) / (c + ".traineddata")).is_file() for c in codes):
        raise ValueError("Set TESSDATA_PREFIX and install the requested language data")
    items, texts = [], []
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        for page in pdf:
            if page.rect.get_area() * (dpi / 72) ** 2 > 32_000_000:
                raise ValueError("OCR raster too large, lower ocr_dpi")
            layer = page.get_textpage_ocr(language="+".join(codes), full=True,
                                          dpi=dpi, tessdata=directory)
            text = page.get_text("text", textpage=layer, sort=True).strip()
            texts.append(text)
            if text:
                items.append({"page_idx": page.number, "type": "text", "text": text})
    return {"pdf_info": items}, texts


def _boxes(data, directory, filename, spans):
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for page in doc:
            if spans:
                boxes = [w[:4] for w in page.get_text("words")]
            else:
                boxes = [b[:4] for b in page.get_text("blocks")]
            for box in boxes:
                page.draw_rect(box, color=(0.1, 0.45, 0.8), width=0.5)
        (Path(directory) / Path(filename).name).write_bytes(doc.tobytes())


def draw_layout_bbox(info, data, directory, filename):
    _boxes(data, directory, filename, False)


def draw_span_bbox(info, data, directory, filename):
    _boxes(data, directory, filename, True)
