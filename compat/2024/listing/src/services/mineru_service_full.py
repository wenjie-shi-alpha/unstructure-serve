# Copyright (c) Opendatalab. All rights reserved.

import copy
import json
import os
from pathlib import Path

from loguru import logger

from src.services.pdf_compat import (
    select_pdf_pages, prepare_env, read_fn,
    FileBasedDataWriter,
    draw_layout_bbox,
    draw_span_bbox,
    MakeMode,
    ocr_doc_analyze,
    pipeline_doc_analyze,
    pipeline_union_make,
    pipeline_result_to_middle_json,
    ocr_union_make,
)

def do_parse(
    output_dir,
    pdf_file_names: list[str],
    pdf_bytes_list: list[bytes],
    p_lang_list: list[str],
    backend="pipeline",
    parse_method="auto",
    p_formula_enable=False,
    p_table_enable=True,
    ocr_dpi=200,
    f_draw_layout_bbox=True,
    f_draw_span_bbox=True,
    f_dump_md=False,
    f_dump_middle_json=False,
    f_dump_model_output=False,
    f_dump_orig_pdf=False,
    f_dump_content_list=False,
    f_make_md_mode=MakeMode.MM_MD,
    start_page_id=0,
    end_page_id=None,
    return_content_list=True,
):
    if backend == "pipeline" and parse_method != "ocr":
        for idx, pdf_bytes in enumerate(pdf_bytes_list):
            new_pdf_bytes = select_pdf_pages(
                pdf_bytes, start_page_id, end_page_id
            )
            pdf_bytes_list[idx] = new_pdf_bytes

        infer_results, all_image_lists, all_pdf_docs, lang_list, ocr_enabled_list = (
            pipeline_doc_analyze(
                pdf_bytes_list,
                p_lang_list,
                parse_method=parse_method,
                formula_enable=p_formula_enable,
                table_enable=p_table_enable,
            )
        )

        for idx, model_list in enumerate(infer_results):
            model_json = copy.deepcopy(model_list)
            pdf_file_name = pdf_file_names[idx]
            local_image_dir, local_md_dir = prepare_env(output_dir, pdf_file_name, parse_method)
            image_writer, md_writer = FileBasedDataWriter(local_image_dir), FileBasedDataWriter(
                local_md_dir
            )

            images_list = all_image_lists[idx]
            pdf_doc = all_pdf_docs[idx]
            _lang = lang_list[idx]
            _ocr_enable = ocr_enabled_list[idx]
            middle_json = pipeline_result_to_middle_json(
                model_list, images_list, pdf_doc, image_writer, _lang, _ocr_enable, p_formula_enable
            )

            pdf_info = middle_json["pdf_info"]

            pdf_bytes = pdf_bytes_list[idx]
            if f_draw_layout_bbox:
                draw_layout_bbox(pdf_info, pdf_bytes, local_md_dir, f"{pdf_file_name}_layout.pdf")

            if f_draw_span_bbox:
                draw_span_bbox(pdf_info, pdf_bytes, local_md_dir, f"{pdf_file_name}_span.pdf")

            if f_dump_orig_pdf:
                md_writer.write(
                    f"{pdf_file_name}_origin.pdf",
                    pdf_bytes,
                )

            if f_dump_md:
                image_dir = str(os.path.basename(local_image_dir))
                md_content_str = pipeline_union_make(pdf_info, f_make_md_mode, image_dir)
                md_writer.write_string(
                    f"{pdf_file_name}.md",
                    md_content_str,
                )

            if f_dump_content_list or return_content_list:
                image_dir = str(os.path.basename(local_image_dir))
                content_list = pipeline_union_make(pdf_info, MakeMode.CONTENT_LIST, image_dir)

                if f_dump_content_list:
                    md_writer.write_string(
                        f"{pdf_file_name}_content_list.json",
                        json.dumps(content_list, ensure_ascii=False, indent=4),
                    )

            if f_dump_middle_json:
                md_writer.write_string(
                    f"{pdf_file_name}_middle.json",
                    json.dumps(middle_json, ensure_ascii=False, indent=4),
                )

            if f_dump_model_output:
                md_writer.write_string(
                    f"{pdf_file_name}_model.json",
                    json.dumps(model_json, ensure_ascii=False, indent=4),
                )

            logger.info(f"local output dir is {local_md_dir}")
    else:
        if backend not in ("pipeline", "ocr"):
            raise ValueError("Expected pipeline or ocr")

        f_draw_span_bbox = False
        parse_method = "ocr"
        for idx, pdf_bytes in enumerate(pdf_bytes_list):
            pdf_file_name = pdf_file_names[idx]
            pdf_bytes = select_pdf_pages(
                pdf_bytes, start_page_id, end_page_id
            )
            local_image_dir, local_md_dir = prepare_env(output_dir, pdf_file_name, parse_method)
            image_writer, md_writer = FileBasedDataWriter(local_image_dir), FileBasedDataWriter(
                local_md_dir
            )
            middle_json, infer_result = ocr_doc_analyze(
                pdf_bytes, language=p_lang_list[idx], dpi=ocr_dpi
            )

            pdf_info = middle_json["pdf_info"]

            if f_draw_layout_bbox:
                draw_layout_bbox(pdf_info, pdf_bytes, local_md_dir, f"{pdf_file_name}_layout.pdf")

            if f_draw_span_bbox:
                draw_span_bbox(pdf_info, pdf_bytes, local_md_dir, f"{pdf_file_name}_span.pdf")

            if f_dump_orig_pdf:
                md_writer.write(
                    f"{pdf_file_name}_origin.pdf",
                    pdf_bytes,
                )

            if f_dump_md:
                image_dir = str(os.path.basename(local_image_dir))
                md_content_str = ocr_union_make(pdf_info, f_make_md_mode, image_dir)
                md_writer.write_string(
                    f"{pdf_file_name}.md",
                    md_content_str,
                )

            if f_dump_content_list or return_content_list:
                image_dir = str(os.path.basename(local_image_dir))
                content_list = ocr_union_make(pdf_info, MakeMode.CONTENT_LIST, image_dir)

                if f_dump_content_list:
                    md_writer.write_string(
                        f"{pdf_file_name}_content_list.json",
                        json.dumps(content_list, ensure_ascii=False, indent=4),
                    )

            if f_dump_middle_json:
                md_writer.write_string(
                    f"{pdf_file_name}_middle.json",
                    json.dumps(middle_json, ensure_ascii=False, indent=4),
                )

            if f_dump_model_output:
                model_output = ("\n" + "-" * 50 + "\n").join(infer_result)
                md_writer.write_string(
                    f"{pdf_file_name}_model_output.txt",
                    model_output,
                )

            logger.info(f"local output dir is {local_md_dir}")

    if return_content_list:
        return content_list, local_md_dir

def parse_doc(
    path_list: list[Path],
    output_dir,
    lang="ch",
    backend="pipeline",
    method="auto",
    ocr_dpi=200,
    start_page_id=0,
    end_page_id=None,
):
    """
    Parameter description:
    path_list: List of document paths to be parsed, can be PDF or image files.
    output_dir: Output directory for storing parsing results.
    lang: OCR language. Use ch for simplified Chinese or en for English.
        A Tesseract language code such as chi_tra is accepted as well.
        Set TESSDATA_PREFIX to the folder containing the trained data.
        Multiple languages can be combined, for example chi_sim+eng.
    backend: select the page processing path.
        pipeline: extract text, images and tables from the native PDF.
        ocr: render each page and recognize the resulting image locally.
        Page indices start at zero in both paths.
        The caller converts them to one-based page numbers for display.
    method: auto, txt or ocr.
        auto: extract an existing text layer and embedded images.
        txt: use the text layer without a recognition pass.
        ocr: recognize every selected page, including scanned documents.
        OCR produces plain text without formula or table reconstruction.
    start_page_id: first page to include.
    end_page_id: last page to include, or None for the last available page.
    ocr_dpi: rendering resolution for OCR, from 72 to 300 dpi.
        Use a lower resolution for unusually large pages.
    """
    try:
        file_name_list = []
        pdf_bytes_list = []
        lang_list = []
        for path in path_list:
            file_name = str(Path(path).stem)
            pdf_bytes = read_fn(path)
            file_name_list.append(file_name)
            pdf_bytes_list.append(pdf_bytes)
            lang_list.append(lang)
        response = do_parse(
            output_dir=output_dir,
            pdf_file_names=file_name_list,
            pdf_bytes_list=pdf_bytes_list,
            p_lang_list=lang_list,
            backend=backend,
            parse_method=method,
            ocr_dpi=ocr_dpi,
            start_page_id=start_page_id,
            end_page_id=end_page_id,
        )
        return response
    except Exception as e:
        raise RuntimeError("Document parsing failed") from e

if __name__ == "__main__":
    __dir__ = os.path.dirname(os.path.abspath(__file__))
    pdf_files_dir = os.path.join(__dir__, "../../pdfs")
    output_dir = os.path.join(__dir__, "./../output")
    pdf_suffixes = [".pdf"]
    image_suffixes = [".png", ".jpeg", ".jpg"]

    doc_path_list = []
    for doc_path in Path(pdf_files_dir).glob("*"):
        if doc_path.suffix in pdf_suffixes + image_suffixes:
            doc_path_list.append(doc_path)

    for path in sorted(doc_path_list):
        content, directory = parse_doc([path], output_dir, backend="pipeline")
        if not any(item.get("text", "").strip() for item in content):
            content, directory = parse_doc([path], output_dir, backend="ocr")
        target = Path(directory) / "content.json"
        target.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
        logger.info("Saved {} blocks to {}", len(content), target)
