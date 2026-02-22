"""
Gemini API client wrapper — uses the new google-genai SDK for faster responses.
Supports streaming text generation and audio transcription.
"""
from __future__ import annotations

import time
from typing import Optional, Iterator

try:
    from google import genai
    from google.genai import types as genai_types
    _NEW_SDK = True
except ImportError:
    # Fallback to legacy SDK
    import google.generativeai as genai  # type: ignore
    _NEW_SDK = False


MAX_RETRIES = 3
RETRY_BACKOFF_BASE = 1.5  # seconds (reduced from 2.0 for faster retries)


class GeminiClient:
    """
    Thread-safe Gemini API client.
    Uses the new google-genai SDK for lower latency + streaming.
    Falls back to google-generativeai if new SDK is not installed.
    """

    def __init__(self, api_key: str, model: str = "gemini-2.0-flash"):
        if not api_key:
            raise ValueError("Gemini API key is required. Set it in Settings or .env file.")
        self._api_key = api_key
        self._model_name = model
        self._init_client()

    def _init_client(self) -> None:
        if _NEW_SDK:
            self._client = genai.Client(api_key=self._api_key)
        else:
            genai.configure(api_key=self._api_key)
            self._model = genai.GenerativeModel(self._model_name)

    def reconfigure(self, api_key: str, model: str = "gemini-2.0-flash") -> None:
        """Update the API key or model at runtime (called from Settings)."""
        self._api_key = api_key
        self._model_name = model
        self._init_client()

    # ------------------------------------------------------------------
    # Core generation
    # ------------------------------------------------------------------

    def generate(self, prompt: str, generation_config: Optional[dict] = None) -> str:
        """
        Generate a text response from a prompt string.
        Returns the response text, or raises on unrecoverable error.
        """
        cfg = generation_config or {}
        temperature = cfg.get("temperature", 0.7)
        max_tokens = cfg.get("max_output_tokens", 1024)

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                if _NEW_SDK:
                    response = self._client.models.generate_content(
                        model=self._model_name,
                        contents=prompt,
                        config=genai_types.GenerateContentConfig(
                            temperature=temperature,
                            max_output_tokens=max_tokens,
                        ),
                    )
                    return response.text.strip()
                else:
                    config = genai.types.GenerationConfig(
                        temperature=temperature,
                        max_output_tokens=max_tokens,
                    )
                    response = self._model.generate_content(prompt, generation_config=config)
                    return response.text.strip()
            except Exception as e:
                err_str = str(e).lower()
                if "quota" in err_str or "resource_exhausted" in err_str or "rate" in err_str:
                    wait = RETRY_BACKOFF_BASE ** attempt
                    print(f"[GeminiClient] Rate limited. Waiting {wait:.1f}s (attempt {attempt})")
                    time.sleep(wait)
                elif attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF_BASE ** attempt)
                else:
                    raise RuntimeError(f"Gemini API error after {MAX_RETRIES} retries: {e}") from e

        raise RuntimeError("Gemini API failed after maximum retries.")

    def generate_stream(self, prompt: str, generation_config: Optional[dict] = None) -> Iterator[str]:
        """
        Stream text response chunks — yields tokens as they arrive.
        Use this to show results progressively without waiting for full response.
        """
        cfg = generation_config or {}
        temperature = cfg.get("temperature", 0.7)
        max_tokens = cfg.get("max_output_tokens", 1024)

        if _NEW_SDK:
            for chunk in self._client.models.generate_content_stream(
                model=self._model_name,
                contents=prompt,
                config=genai_types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
            ):
                if chunk.text:
                    yield chunk.text
        else:
            # Legacy SDK streaming
            response = self._model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
                stream=True,
            )
            for chunk in response:
                if chunk.text:
                    yield chunk.text

    def generate_with_audio(self, prompt: str, wav_bytes: bytes) -> str:
        """
        Send audio + prompt to Gemini and return generated text.
        Used for transcription + response in a single call.
        """
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                if _NEW_SDK:
                    response = self._client.models.generate_content(
                        model=self._model_name,
                        contents=[
                            prompt,
                            genai_types.Part.from_bytes(
                                data=wav_bytes,
                                mime_type="audio/wav",
                            ),
                        ],
                        config=genai_types.GenerateContentConfig(
                            max_output_tokens=1024,
                            temperature=0.7,
                        ),
                    )
                    return response.text.strip()
                else:
                    response = self._model.generate_content([
                        prompt,
                        {"mime_type": "audio/wav", "data": wav_bytes},
                    ])
                    return response.text.strip()
            except Exception as e:
                if attempt == MAX_RETRIES:
                    raise RuntimeError(f"Gemini audio API error: {e}") from e
                time.sleep(RETRY_BACKOFF_BASE ** attempt)

        raise RuntimeError("Gemini audio API failed after maximum retries.")

    def generate_with_audio_stream(self, prompt: str, wav_bytes: bytes) -> Iterator[str]:
        """
        Stream audio+prompt response — yields tokens as they arrive for faster perceived latency.
        """
        if _NEW_SDK:
            for chunk in self._client.models.generate_content_stream(
                model=self._model_name,
                contents=[
                    prompt,
                    genai_types.Part.from_bytes(
                        data=wav_bytes,
                        mime_type="audio/wav",
                    ),
                ],
                config=genai_types.GenerateContentConfig(
                    max_output_tokens=1024,
                    temperature=0.7,
                ),
            ):
                if chunk.text:
                    yield chunk.text
        else:
            # Legacy SDK — streaming with audio
            response = self._model.generate_content(
                [prompt, {"mime_type": "audio/wav", "data": wav_bytes}],
                stream=True,
            )
            for chunk in response:
                if chunk.text:
                    yield chunk.text

    def test_connection(self) -> bool:
        """Quick connectivity test — returns True if API key is valid."""
        try:
            list(self.generate_stream("Say 'ok'", {"max_output_tokens": 5}))
            return True
        except Exception:
            return False
