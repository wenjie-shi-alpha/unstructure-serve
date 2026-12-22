from PIL import Image
from src.config.config import GENIMI_API_KEY


def vision_completion_genimi(image_path, context="", model=None):
    import google.generativeai as genai
    genai.configure(api_key=GENIMI_API_KEY)
    engine = genai.GenerativeModel(model or "gemini-1.5-flash")
    prompt = "Describe only visible details in the language of the context.\n" + context
    with Image.open(image_path) as img:
        reply = engine.generate_content([prompt, img])
    return reply.text
