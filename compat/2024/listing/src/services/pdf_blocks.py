"""Map PDF blocks into the legacy content-list interface, without the GPU SDK."""
from pathlib import Path
import html
import pymupdf

MAX_PAGES = 250
MAX_ASSETS = 500
MAX_PIXELS = 20_000_000


def _text(block):
    return "\n".join(
        "".join(span["text"] for span in line["spans"])
        for line in block.get("lines", [])
    ).strip()


def _table(rows):
    body = []
    for row in rows:
        cells = "".join("<td>" + html.escape(str(value or "")) + "</td>" for value in row)
        body.append("<tr>" + cells + "</tr>")
    return "<table>" + "".join(body) + "</table>"


def parse_doc(paths, output_dir):
    if len(paths) != 1:
        raise ValueError("Pass one PDF per request")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    items = []
    assets = 0
    with pymupdf.open(paths[0]) as pdf:
        if not pdf.is_pdf or pdf.needs_pass or not 0 < len(pdf) <= MAX_PAGES:
            raise ValueError("Expected an unlocked PDF of 1 to 250 pages")
        for page_idx, page in enumerate(pdf):
            page_items = []
            tables = page.find_tables().tables
            for table in tables:
                page_items.append((table.bbox[1], table.bbox[0], {
                    "type": "table", "table_body": _table(table.extract()),
                    "page_idx": page_idx,
                }))
            blocks = page.get_text("dict", sort=True)["blocks"]
            for block in blocks:
                x, y, right, bottom = block["bbox"]
                item = {"page_idx": page_idx}
                if block["type"] == 0:
                    if any(pymupdf.Point((x+right)/2, (y+bottom)/2)
                           in pymupdf.Rect(t.bbox) for t in tables):
                        continue
                    text = _text(block)
                    if not text:
                        continue
                    item.update(type="text", text=text)
                    spans = [s for line in block["lines"] for s in line["spans"]]
                    if len(text) < 100 and spans and max(s["size"] for s in spans) >= 13:
                        item["text_level"] = 1
                elif block["type"] == 1:
                    assets += 1
                    if assets > MAX_ASSETS or block["width"] * block["height"] > MAX_PIXELS:
                        raise ValueError("Document image limits exceeded")
                    name = f"figure-{assets:04d}.jpg"
                    from PIL import Image
                    import io
                    with Image.open(io.BytesIO(block["image"])) as image:
                        image.convert("RGB").save(root / name, "JPEG", quality=90)
                    item.update(type="image", img_path=name)
                else:
                    continue
                page_items.append((y, x, item))
            items.extend(row[2] for row in sorted(page_items, key=lambda r: r[:2]))
    return items, str(root)
