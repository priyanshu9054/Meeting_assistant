"""
Audio transcription — converts raw PCM bytes to text.
Primary: Gemini audio API.
Fallback: openai-whisper (if installed locally).
"""
from __future__ import annotations

import io
import os
import struct
import tempfile
import wave
from pathlib import Path
from typing import Optional


# ------------------------------------------------------------------
# WAV helpers
# ------------------------------------------------------------------

def pcm_to_wav(pcm_bytes: bytes, sample_rate: int = 16000, channels: int = 1) -> bytes:
    """Wrap raw PCM bytes in a WAV container and return WAV bytes."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def save_wav(pcm_bytes: bytes, path: str, sample_rate: int = 16000) -> None:
    """Save PCM bytes to a WAV file."""
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)


# ------------------------------------------------------------------
# Transcriber
# ------------------------------------------------------------------

class Transcriber:
    """
    Transcribes a PCM audio segment to text.
    Strategy:
      1. Try Gemini audio transcription (sends WAV to Gemini).
      2. Fall back to local Whisper if gemini fails or key missing.
      3. Fall back to empty string with error message if both fail.
    """

    def __init__(self, gemini_client=None):
        """
        Args:
            gemini_client: An initialized GeminiClient instance.
                           If None, transcription falls back to Whisper only.
        """
        self._client = gemini_client
        self._whisper_model = None
        self._whisper_available = self._check_whisper()

    def _check_whisper(self) -> bool:
        try:
            import whisper  # noqa
            return True
        except ImportError:
            return False

    def _load_whisper(self):
        if self._whisper_model is None:
            import whisper
            self._whisper_model = whisper.load_model("base")
        return self._whisper_model

    def transcribe(self, pcm_bytes: bytes) -> str:
        """
        Transcribe PCM audio to text.
        Returns the transcript string, or empty string on failure.
        """
        # Save to temp WAV for both paths
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            wav_path = tf.name
        try:
            save_wav(pcm_bytes, wav_path)

            # Primary: Gemini
            if self._client is not None:
                try:
                    return self._transcribe_with_gemini(wav_path)
                except Exception as e:
                    print(f"[Transcriber] Gemini transcription failed: {e}")

            # Fallback: Whisper
            if self._whisper_available:
                try:
                    return self._transcribe_with_whisper(wav_path)
                except Exception as e:
                    print(f"[Transcriber] Whisper transcription failed: {e}")

            return ""
        finally:
            try:
                os.unlink(wav_path)
            except OSError:
                pass

    def _transcribe_with_gemini(self, wav_path: str) -> str:
        """Use Gemini to transcribe the WAV file."""
        import google.generativeai as genai
        model = genai.GenerativeModel("gemini-1.5-pro")

        with open(wav_path, "rb") as f:
            wav_bytes = f.read()

        prompt = (
            "Transcribe the following audio accurately. "
            "Return ONLY the transcribed text, no labels or commentary."
        )
        response = model.generate_content([
            prompt,
            {"mime_type": "audio/wav", "data": wav_bytes},
        ])
        return response.text.strip()

    def _transcribe_with_whisper(self, wav_path: str) -> str:
        """Use local Whisper to transcribe the WAV file."""
        model = self._load_whisper()
        result = model.transcribe(wav_path, language="en")
        return result["text"].strip()
