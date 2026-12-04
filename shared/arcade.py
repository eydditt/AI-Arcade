import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

def setting(name, default=None):
    value = os.getenv(name, "").strip()

    if value:
        return value

    if default is None:
        raise RuntimeError(f"{name} is missing from .env")

    return default

def llm_settings():
    return {
        "LLM_PROVIDER": setting("LLM_PROVIDER", "fake"),
        "LLM_MODEL": setting("LLM_MODEL", "fake"),
        "LLM_API_KEY": setting("LLM_API_KEY", ""),
        "LLM_BASE_URL": setting("LLM_BASE_URL", "")
    }

def is_fake():
    return setting("LLM_PROVIDER", "fake").lower() == "fake"
