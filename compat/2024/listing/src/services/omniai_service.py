import base64
from openai import AsyncOpenAI
from src.services.minio_storage import iter_pdf_page_jpegs

from src.config.config import OPENAI_API_KEY
from src.models.models import ResponseWithPageNum, TextElementWithPageNum


async def omniai_service(file_path):
    items = []
    async with AsyncOpenAI(api_key=OPENAI_API_KEY) as client:
        for number, data in iter_pdf_page_jpegs(file_path):
            url = "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")
            content = [{"type": "text", "text": "Transcribe all visible text in reading order."},
                       {"type": "image_url", "image_url": {"url": url}}]
            result = await client.chat.completions.create(
                model="gpt-4o-mini", messages=[{"role": "user", "content": content}]
            )
            text = result.choices[0].message.content or ""
            items.append(TextElementWithPageNum(text=text, page_number=number))
    return ResponseWithPageNum(result=items)
