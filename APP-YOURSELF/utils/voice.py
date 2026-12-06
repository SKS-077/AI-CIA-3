"""Voice layer: browser speech synthesis + speech recognition.

Both features run **entirely in the browser** - there is no audio upload, no API
key and no third-party service. Speech synthesis is widely supported; speech
recognition currently requires Chrome or Edge, so every voice input has a typed
fallback and a visible capability message.

Speech recognition uses Streamlit's component protocol directly, so no extra
dependency is required.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

_FRONTEND_DIR = Path(__file__).resolve().parent / "voice_frontend"

_voice_input_component = components.declare_component(
    "ay_voice_input", path=str(_FRONTEND_DIR)
)

_TTS_TEMPLATE = """
<div style="font-family:Inter,Segoe UI,sans-serif;display:flex;align-items:center;gap:.6rem;">
  <button id="aySpeak" style="background:linear-gradient(135deg,rgba(139,92,246,.95),rgba(79,70,229,.95));
    color:#fff;border:1px solid rgba(167,139,250,.55);border-radius:10px;padding:.45rem .85rem;
    font-weight:600;font-size:.82rem;cursor:pointer;">__LABEL__</button>
  <span id="aySpeakStatus" style="color:#9AA3C7;font-size:.76rem;"></span>
</div>
<script>
(() => {
  const text = __TEXT__;
  const btn = document.getElementById('aySpeak');
  const status = document.getElementById('aySpeakStatus');
  const label = __LABEL_JSON__;
  if (!('speechSynthesis' in window)) {
    btn.disabled = true;
    status.textContent = 'Speech synthesis is not available in this browser.';
    return;
  }
  let speaking = false;
  btn.addEventListener('click', () => {
    if (speaking) {
      window.speechSynthesis.cancel();
      speaking = false;
      btn.textContent = label;
      status.textContent = 'Stopped.';
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 1.0;
    utterance.pitch = 1.0;
    utterance.onend = () => { speaking = false; btn.textContent = label; status.textContent = ''; };
    utterance.onerror = () => { speaking = false; btn.textContent = label; status.textContent = 'Playback failed.'; };
    window.speechSynthesis.speak(utterance);
    speaking = true;
    btn.textContent = '⏹ Stop';
    status.textContent = 'Speaking...';
  });
})();
</script>
"""


def available() -> bool:
    """Voice runs client-side, so it is always offered with graceful fallback."""
    return True


def plain_text(markdown: str) -> str:
    """Strip the markdown that would be read aloud as punctuation."""
    text = markdown or ""
    text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"_([^_]+)_", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s*[-*]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"\s+", " ", text)
    return text.strip()[:4000]


def speak_button(text: str, label: str = "🔊 Listen", height: int = 56) -> None:
    """Render a browser button that reads *text* aloud."""
    content = plain_text(text)
    if not content:
        return
    markup = (
        _TTS_TEMPLATE.replace("__LABEL_JSON__", json.dumps(label))
        .replace("__LABEL__", label)
        .replace("__TEXT__", json.dumps(content))
    )
    components.html(markup, height=height)


def voice_input(key: str = "voice_input") -> str | None:
    """Return a transcript produced by browser speech recognition, if any."""
    value = _voice_input_component(key=key, default=None)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def voice_input_block(location: str) -> str | None:
    """Consistent 'voice question' block used by chat-style surfaces."""
    with st.expander("🎙 Ask by voice (Chrome or Edge)"):
        st.caption(
            "Click Speak, allow microphone access, then talk. The transcript is inserted as your next "
            f"message in {location}. Speech recognition runs in your browser only - nothing is uploaded. "
            "If your browser blocks it, type instead; everything else works the same."
        )
        transcript = voice_input(key=f"voice_{location}")
    if transcript:
        st.caption(f"Transcript: “{transcript}”")
    return transcript
