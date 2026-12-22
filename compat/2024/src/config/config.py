import os
from dotenv import load_dotenv

load_dotenv(".env.local")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GENIMI_API_KEY = os.getenv("GOOGLE_API_KEY", "")
VLLM_API_KEY = os.getenv("VLLM_API_KEY", "")
VLLM_BASE_URL = os.getenv("VLLM_BASE_URL", "")
