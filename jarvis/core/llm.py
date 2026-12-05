"""
One place for JARVIS's text LLM calls.

Google retired `gemini-2.0-flash`, which was hard-coded in three places, so every
typed question and Gemini Live's "what's on my screen" failed with 404. The model
now lives here, defaults to the `gemini-flash-latest` alias (kept current by
Google), and can be pinned with the JARVIS_GEMINI_TEXT_MODEL environment variable.
"""

import logging
_log = logging.getLogger(__name__)

import os
import threading
from typing import List, Optional

GEMINI_TEXT_MODEL = os.getenv("JARVIS_GEMINI_TEXT_MODEL", "gemini-flash-latest")

JARVIS_STYLE = ("You are JARVIS, a witty AI assistant. Keep replies to 1-2 sentences. "
                "Address user as 'sir'. Never break character.")

REQUEST_TIMEOUT_MS = int(os.getenv("JARVIS_LLM_TIMEOUT_MS", "15000"))

_clients = {}
_lock = threading.Lock()


def gemini_client(api_key: Optional[str] = None):
    """A cached google-genai client for the key (GEMINI_API_KEY by default), or None."""
    key = api_key or os.getenv("GEMINI_API_KEY", "")
    if not key:
        return None
    with _lock:
        if key not in _clients:
            from google import genai
            from google.genai import types
            # Without a timeout the client waits forever: under heavy demand a
            # request never returned and froze the whole server.
            _clients[key] = genai.Client(api_key=key,
                                         http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS))
        return _clients[key]


# Tried in order when a model is overloaded (503), rate-limited (429) or retired (404).
FALLBACK_MODELS = [m for m in dict.fromkeys(
    [GEMINI_TEXT_MODEL, "gemini-flash-latest", "gemini-2.5-flash", "gemini-flash-lite-latest"]) if m]
_RETRYABLE = ("503", "UNAVAILABLE", "504", "DEADLINE_EXCEEDED", "429", "RESOURCE_EXHAUSTED",
              "404", "NOT_FOUND", "timed out", "Timeout", "ReadTimeout")


# ── Offline: a local model through Ollama (https://ollama.com) ────────────────
# Opt-in: set JARVIS_LOCAL_LLM to an installed model ("llama3.2:3b", "qwen2.5:3b",
# "phi3:mini" ...). It answers when there is no Gemini key, when Gemini can't be
# reached (offline, outage, quota), and as the knowledge layer's last resort.
# Nothing leaves the PC. JARVIS_LOCAL_LLM_URL changes the address (it must be
# this PC or your own network; the default is Ollama's own).
LOCAL_LLM_URL = os.getenv("JARVIS_LOCAL_LLM_URL", "http://127.0.0.1:11434")
LOCAL_TIMEOUT_S = float(os.getenv("JARVIS_LOCAL_LLM_TIMEOUT", "60"))


def local_llm_model() -> str:
    return os.getenv("JARVIS_LOCAL_LLM", "").strip()


def local_llm_enabled() -> bool:
    return bool(local_llm_model())


def ask_local(user_text: str, system: str = JARVIS_STYLE) -> Optional[str]:
    """Ask the local Ollama model; None if it is not configured or not running."""
    model = local_llm_model()
    if not model:
        return None
    import json
    import urllib.error
    import urllib.request
    body = json.dumps({"model": model, "stream": False,
                       "messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": user_text}]}).encode("utf-8")
    req = urllib.request.Request(f"{LOCAL_LLM_URL.rstrip('/')}/api/chat", data=body,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=LOCAL_TIMEOUT_S) as r:
            reply = json.loads(r.read().decode("utf-8")).get("message", {}).get("content", "")
        return reply.strip() or None
    except (urllib.error.URLError, OSError, ValueError) as e:
        _log.warning(f"[LLM] Local model {model} at {LOCAL_LLM_URL} unavailable: {str(e)[:120]}")
        return None


def any_llm_available() -> bool:
    """A cloud key or a local model is configured (it may still be unreachable)."""
    return gemini_client() is not None or local_llm_enabled()


def ask_gemini(user_text: str, system: str = JARVIS_STYLE, api_key: Optional[str] = None,
               images: Optional[List[bytes]] = None) -> Optional[str]:
    """Ask the model, falling back through FALLBACK_MODELS when one is
    unavailable, then to the local model (text only) if one is configured.
    images: PNG bytes (e.g. a screenshot) to ask about.
    Returns the reply, or None if every model failed (logged)."""
    reply = _ask_cloud(user_text, system, api_key, images)
    if reply is None and not images:
        reply = ask_local(user_text, system)
    return reply


def _ask_cloud(user_text, system, api_key, images) -> Optional[str]:
    client = gemini_client(api_key)
    if client is None:
        return None
    contents = f"{system}\n\nUser says: {user_text}"
    if images:
        from google.genai import types
        contents = [contents] + [types.Part.from_bytes(data=png, mime_type="image/png") for png in images]
    for model in FALLBACK_MODELS:
        try:
            resp = client.models.generate_content(model=model, contents=contents)
            text = getattr(resp, "text", None)
            if text:
                return text.strip()
        except Exception as e:
            _log.warning(f"[LLM] Gemini ({model}) error: {str(e)[:120]}")
            if not any(code in str(e) for code in _RETRYABLE):
                return None  # e.g. bad key: other models won't help
    return None
