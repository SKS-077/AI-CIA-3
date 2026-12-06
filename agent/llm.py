"""OPTIONAL Gemini narrative layer.

The rule-based engine is always the source of truth. When ``GEMINI_API_KEY`` is
configured, Gemini is asked to *rewrite* the grounded draft in the user's
communication style. It receives the profile context and the draft, and is
explicitly forbidden from adding facts. Any failure - missing key, network
error, quota, malformed response - silently falls back to the rule-based text.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import config

_last_error: str | None = None

SYSTEM_PROMPT = """You are the language layer of "APP YOURSELF", a digital-twin demo.
You will receive: (1) a PROFILE CONTEXT, (2) the USER QUESTION, (3) a GROUNDED DRAFT.
Rewrite the draft so it reads naturally in the requested communication style.

Absolute rules:
- Use ONLY facts that appear in the PROFILE CONTEXT or the GROUNDED DRAFT.
- Never invent personal memories, events, ages, jobs, names of friends or achievements.
- Keep every number, score, label, option name and percentage exactly as given.
- Keep the simulation caveat at the end.
- Do not give medical, legal or financial advice beyond the draft's framing.
- Answer in the same language as the user's question.
- Maximum 220 words, no headings larger than bold text."""


def available() -> bool:
    return bool(config.GEMINI_ENABLED)


def status() -> dict:
    return {
        "enabled": available(),
        "model": config.GEMINI_MODEL if available() else None,
        "last_error": _last_error,
    }


def _post(payload: dict) -> dict | None:
    url = config.GEMINI_ENDPOINT.format(model=config.GEMINI_MODEL)
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": config.GEMINI_API_KEY,
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=config.GEMINI_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def enhance(kb, question: str, draft: str, history: list[dict] | None = None) -> str | None:
    """Return a rewritten answer, or None to keep the deterministic one."""
    global _last_error
    if not available():
        return None

    recent = ""
    if history:
        tail = history[-4:]
        recent = "\n".join(f"{item.get('role')}: {str(item.get('content'))[:240]}" for item in tail)

    prompt = (
        f"PROFILE CONTEXT:\n{kb.context_block()}\n\n"
        f"RECENT CONVERSATION (may be empty):\n{recent or '(none)'}\n\n"
        f"USER QUESTION:\n{question}\n\n"
        f"GROUNDED DRAFT:\n{draft}\n\n"
        f"REQUESTED STYLE: {kb.communication_style}.\n"
        "Rewrite the draft now."
    )

    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.55,
            "topP": 0.9,
            "maxOutputTokens": 800,
        },
    }

    try:
        data = _post(payload)
        candidates = (data or {}).get("candidates") or []
        if not candidates:
            _last_error = "Gemini returned no candidates."
            return None
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts).strip()
        if len(text) < 40:
            _last_error = "Gemini response was too short to use."
            return None
        _last_error = None
        return text
    except urllib.error.HTTPError as exc:
        _last_error = f"Gemini HTTP {exc.code}"
        return None
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as exc:
        _last_error = f"Gemini unavailable ({type(exc).__name__})"
        return None
