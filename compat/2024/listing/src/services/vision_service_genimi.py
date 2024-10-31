from typing import Optional

from PIL import Image
import google.generativeai as genai

from src.config.config import GENIMI_API_KEY

genai.configure(api_key=GENIMI_API_KEY)

DEFAULT_VISION_MODEL = "gemini-1.5-flash"

def _resolve_model(explicit: Optional[str] = None) -> str:
    if explicit:
        return explicit
    return DEFAULT_VISION_MODEL

def vision_completion_genimi(
    image_path: str, context: str = "", model: Optional[str] = None
) -> str:
    image = Image.open(image_path)
    prompt = "What is in this image? Only return neat facts."

    if context:
        prompt = (
            "Analyze this image with the following context:\n"
            f"{context}\n"
            "Describe the image considering this context. Only return neat facts in the language of the context."
        )

    with image:
        client = genai.GenerativeModel(_resolve_model(model))
        response = client.generate_content([image, prompt])

    return response.text
