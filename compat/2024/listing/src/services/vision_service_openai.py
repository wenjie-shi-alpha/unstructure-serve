import base64
from typing import Optional

from openai import OpenAI

from src.config.config import OPENAI_API_KEY

client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

DEFAULT_VISION_MODEL = "gpt-4o"

def encode_image(image_path: str) -> str:
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("utf-8")

def _resolve_model(explicit: Optional[str] = None) -> str:
    if explicit:
        return explicit
    return DEFAULT_VISION_MODEL

def vision_completion_openai(
    image_path: str,
    context: str = "",
    model: Optional[str] = None,
) -> str:
    base64_image = encode_image(image_path)
    prompt = "What is in this image? Only return neat facts."

    if context:
        prompt = (
            "Analyze this image with the following context:\n"
            f"{context}\n"
            "Describe the image considering this context. Only return neat facts in the language of the context."
        )

    response = client.chat.completions.create(
        model=_resolve_model(model),
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": prompt,
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_image}",
                        },
                    },
                ],
            }
        ],
    )
    return response.choices[0].message.content
