import os
import re
import tempfile
from typing import Dict, List, Optional, Sequence, Tuple, Union

from loguru import logger

from src.models.models import ResponseWithPageNum, TextElementWithPageNum
from src.services.mineru_service_full import parse_doc
from src.services.vision_service import (
    VisionModel,
    VisionProvider,
    vision_completion,
)

def _env_context_window() -> int:
    raw_value = os.getenv("VISION_CONTEXT_WINDOW")
    if raw_value is None:
        return 2
    try:
        parsed = int(raw_value)
        return min(20, max(parsed, 0))
    except (TypeError, ValueError):
        logger.warning(
            "Invalid VISION_CONTEXT_WINDOW={}, falling back to default (2).",
            raw_value,
        )
        return 2

CONTEXT_WINDOW = _env_context_window()

def clean_text(text: str) -> str:
    """Clean text to remove surrogate characters and other problematic encodings."""
    if not text:
        return ""
    text = re.sub(r"[\ud800-\udfff]", "", text)
    try:
        return text.encode("utf-8", errors="ignore").decode("utf-8")
    except UnicodeError:
        return text.encode("ascii", errors="ignore").decode("ascii")

def image_text(item: Dict) -> str:
    captions = item.get("img_caption") or []
    footnotes = item.get("img_footnote") or []
    text = "\n".join([*captions, *footnotes])
    return clean_text(text)

def table_text(item: Dict) -> str:
    text = "\n".join(
        filter(
            None,
            [
                "\n".join(item.get("table_caption", [])),
                item.get("table_body", ""),
                "\n".join(item.get("table_footnote", [])),
            ],
        )
    )
    return clean_text(text)

def _nearby(blocks, anchor, step, limit):
    parts = []
    cursor = anchor + step
    while 0 <= cursor < len(blocks) and len(parts) < limit:
        text = blocks[cursor]["text"].strip()
        if text:
            parts.append(text)
        cursor += step
    if step < 0:
        parts.reverse()
    return "\n".join(parts)

def _build_context_blocks(content_list: List[Dict]) -> List[Dict]:
    blocks = []
    for item in content_list:
        kind = item.get("type")
        if kind == "table":
            text = table_text(item)
        elif kind == "image":
            text = image_text(item)
        elif kind in ("text", "equation"):
            text = clean_text(item.get("text") or "")
        else:
            continue
        # Keep a position even for figures without captions on the same page.
        if text.strip() or kind == "image":
            blocks.append({"text": text, "orig_item": item})
    return blocks

def _reindex_blocks(blocks: List[Dict]) -> Dict[int, int]:
    return {
        id(block.get("orig_item")): idx
        for idx, block in enumerate(blocks)
        if block.get("orig_item") is not None
    }

def _resolve_context_windows(
    working_blocks: List[Dict], cur_idx: Optional[int], item: Dict
) -> Dict[str, str]:
    if cur_idx is None or not 0 <= cur_idx < len(working_blocks):
        return {"before": "", "after": ""}
    return {
        "before": _nearby(working_blocks, cur_idx, -1, CONTEXT_WINDOW),
        "after": _nearby(working_blocks, cur_idx, 1, CONTEXT_WINDOW),
    }

def _build_vision_prompt(item: Dict, contexts: Dict[str, str]) -> Tuple[str, List[Tuple[str, str]]]:
    captions = "\n".join(item.get("img_caption") or [])
    footnotes = "\n".join(item.get("img_footnote") or [])
    prompt_parts: List[Tuple[str, str]] = []
    if captions.strip():
        prompt_parts.append(("Image caption", captions))
    if footnotes.strip():
        prompt_parts.append(("Image footnote", footnotes))
    if contexts["before"].strip():
        prompt_parts.append(("Context before", contexts["before"]))
    if contexts["after"].strip():
        prompt_parts.append(("Context after", contexts["after"]))
    prompt_lines = [f"{label}: {value}" for label, value in prompt_parts]
    return "\n".join(prompt_lines), prompt_parts

def _log_vision_prompt(
    page_number: int, contexts: Dict[str, str], prompt_parts: Sequence[Tuple[str, str]]
) -> None:
    logger.info(
        "Vision page={} sections={} context_chars={}",
        page_number,
        len(prompt_parts),
        sum(len(value) for value in contexts.values()),
    )

def parse_with_images(
    file_path: str,
    *,
    vision_provider: Optional[VisionProvider] = None,
    vision_model: Optional[Union[VisionModel, str]] = None,
) -> List[Dict[str, object]]:
    """Run MinerU parsing (GPU scheduler friendly) then enrich figures via multimodal vision."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        content_list, output_dir = parse_doc([file_path], tmp_dir)

        working_blocks = _build_context_blocks(content_list)
        item_to_block_idx = _reindex_blocks(working_blocks)

        result_items: List[Dict[str, object]] = []
        total_images = sum(
            1
            for item in content_list
            if item["type"] == "image" and item.get("img_path") and item["img_path"].strip()
        )
        image_count = 0

        for item in content_list:
            cur_idx = item_to_block_idx.get(id(item))
            page_number = int(item.get("page_idx", 0)) + 1

            if item["type"] == "image" and item.get("img_path") and item["img_path"].strip():
                root = os.path.realpath(output_dir)
                img_path = os.path.realpath(os.path.join(root, item["img_path"]))
                if os.path.commonpath([root, img_path]) != root:
                    raise ValueError("Image outside parse output directory")
                if not os.path.exists(img_path):
                    logger.info(
                        f"Skipping image on page {page_number}: file not found at {img_path}"
                    )
                    continue

                image_count += 1
                logger.info(
                    f"Processing image {image_count}/{total_images} on page {page_number}..."
                )

                contexts = _resolve_context_windows(working_blocks, cur_idx, item)
                prompt, prompt_parts = _build_vision_prompt(item, contexts)
                _log_vision_prompt(page_number, contexts, prompt_parts)

                logger.info(f"Image path: {img_path}")
                logger.info(f"Calling vision completion for image {image_count}/{total_images}...")

                try:
                    vision_result = clean_text(
                        vision_completion(
                            img_path,
                            prompt,
                            provider=vision_provider,
                            model=vision_model,
                        )
                    )
                    logger.info(
                        f"✓ Vision analysis complete for image {image_count}/{total_images}"
                    )

                    vision_block = {
                        "type": "image_vision_desc",
                        "text": vision_result,
                        "page_idx": item.get("page_idx", -1),
                        "orig_item": item,
                    }
                    insert_idx = cur_idx + 1 if cur_idx is not None else len(working_blocks)
                    working_blocks.insert(insert_idx, vision_block)
                    item_to_block_idx = _reindex_blocks(working_blocks)

                    base_text = image_text(item)
                    if base_text:
                        combined_text = f"{base_text}\nImage Description: {vision_result}"
                    else:
                        combined_text = f"Image Description: {vision_result}"
                    result_items.append(
                        {
                            "text": combined_text,
                            "page_number": page_number,
                        }
                    )
                except Exception as exc:  # noqa: broad-except - vision call can fail
                    logger.info(f"Error processing image {image_count}/{total_images}: {str(exc)}")
                    img_txt = image_text(item)
                    if img_txt.strip():
                        result_items.append({"text": img_txt, "page_number": page_number})

            elif item["type"] in ("text", "equation") and item.get("text", "").strip():
                result_items.append({"text": clean_text(item["text"]), "page_number": page_number})
            elif item["type"] == "table" and (
                item.get("table_caption") or item.get("table_body") or item.get("table_footnote")
            ):
                result_items.append({"text": table_text(item), "page_number": page_number})
            elif (
                item["type"] == "image"
                and (item.get("img_caption") or item.get("img_footnote"))
                and not (item.get("img_path") and item["img_path"].strip())
            ):
                img_txt = image_text(item)
                if img_txt.strip():
                    result_items.append({"text": img_txt, "page_number": page_number})

    logger.info(f"Completed processing all {total_images} images")
    return result_items

def mineru_service(file_path: str) -> ResponseWithPageNum:
    payload = parse_with_images(file_path)
    items = [
        TextElementWithPageNum(text=entry["text"], page_number=int(entry["page_number"]))
        for entry in payload
    ]
    return ResponseWithPageNum(result=items)
