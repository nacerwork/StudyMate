"""Provider configuration for the local, single-user app."""
import os
from urllib.parse import urlsplit

from openai import OpenAI
from .schema import StudyError

GOOGLE = "https://generativelanguage.googleapis.com/v1beta/openai/"
OPENAI = "https://api.openai.com/v1/"
DEFAULT_MODEL = "gemini-3.5-flash-lite"


def settings(env):
    def get(name):
        return (os.getenv(name) or env.get(name) or "").strip()

    url = get("STUDYMATE_BASE_URL") or GOOGLE
    if url.rstrip("/") == GOOGLE.rstrip("/"):
        key = get("GEMINI_API_KEY") or get("OPENAI_API_KEY")
        if key.startswith("sk-"):
            key = ""
        return GOOGLE, get("GEMINI_MODEL") or DEFAULT_MODEL, key
    if url.rstrip("/") == OPENAI.rstrip("/"):
        return OPENAI, get("OPENAI_MODEL"), get("OPENAI_API_KEY")
    return url, get("STUDYMATE_MODEL"), get("STUDYMATE_API_KEY")


def make_client(key, model, base_url=GOOGLE):
    if not key or not model:
        raise StudyError("Set an API key and model in Settings.")
    if base_url.rstrip("/") == GOOGLE.rstrip("/") and key.startswith("sk-"):
        raise StudyError("Use a Google AI Studio key or change the provider endpoint.")
    try:
        parsed = urlsplit(base_url)
        local = parsed.hostname in ("localhost", "127.0.0.1", "::1")
        if (not parsed.hostname or parsed.username is not None or parsed.query or parsed.fragment
                or parsed.scheme not in (("http", "https") if local else ("https",))
                or any(c.isspace() or c == chr(92) for c in base_url)):
            raise ValueError
        parsed.port
        return OpenAI(api_key=key, base_url=base_url, timeout=80, max_retries=1)
    except ValueError:
        raise StudyError("Check the provider URL in .env. Use HTTPS or local HTTP.") from None
