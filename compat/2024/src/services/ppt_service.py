from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE


def _paragraphs(shapes):
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _paragraphs(shape.shapes)
        elif shape.has_table:
            for row in shape.table.rows:
                yield "\t".join(cell.text for cell in row.cells)
        elif shape.has_text_frame:
            yield shape.text_frame.text


def unstructure_ppt(file_name):
    result = []
    for number, slide in enumerate(Presentation(file_name).slides, 1):
        paragraphs = list(_paragraphs(slide.shapes))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            paragraphs.append(slide.notes_slide.notes_text_frame.text)
        text = "\n".join(p.strip() for p in paragraphs if p.strip())
        if text:
            result.append((text, number))
    return result
