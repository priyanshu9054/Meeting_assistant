"""
Settings manager — loads and saves configuration to config/config.json.
Supports both .env (API key) and UI-level settings.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

# Load .env if present (API key override)
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

_CONFIG_DIR = Path(__file__).parent
_CONFIG_FILE = _CONFIG_DIR / "config.json"
_DEFAULT_CONFIG_FILE = _CONFIG_DIR / "config.json"

# ------------------------------------------------------------------
# Internal helpers
# ------------------------------------------------------------------

def _load_raw() -> dict:
    if not _CONFIG_FILE.exists():
        return {}
    with open(_CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_raw(data: dict) -> None:
    with open(_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


# ------------------------------------------------------------------
# Public API
# ------------------------------------------------------------------

class Settings:
    """Singleton-style settings accessor."""

    _instance: Optional["Settings"] = None

    def __new__(cls) -> "Settings":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._data = _load_raw()
        return cls._instance

    def reload(self) -> None:
        self._data = _load_raw()

    def get(self, key: str, default: Any = None) -> Any:
        # .env takes precedence for api_key
        if key == "api_key":
            env_key = os.environ.get("GEMINI_API_KEY", "")
            if env_key:
                return env_key
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value

    def save(self) -> None:
        _save_raw(self._data)

    # Typed convenience properties ----------------------------------

    @property
    def api_key(self) -> str:
        return self.get("api_key", "")

    @api_key.setter
    def api_key(self, v: str) -> None:
        self.set("api_key", v)

    @property
    def model(self) -> str:
        return self.get("model", "gemini-1.5-pro")

    @property
    def opacity(self) -> float:
        return float(self.get("opacity", 0.85))

    @opacity.setter
    def opacity(self, v: float) -> None:
        self.set("opacity", max(0.1, min(1.0, v)))

    @property
    def font_size(self) -> int:
        return int(self.get("font_size", 14))

    @font_size.setter
    def font_size(self, v: int) -> None:
        self.set("font_size", v)

    @property
    def auto_clear_seconds(self) -> int:
        return int(self.get("auto_clear_seconds", 60))

    @auto_clear_seconds.setter
    def auto_clear_seconds(self, v: int) -> None:
        self.set("auto_clear_seconds", v)

    @property
    def maintain_history(self) -> bool:
        return bool(self.get("maintain_history", True))

    @maintain_history.setter
    def maintain_history(self, v: bool) -> None:
        self.set("maintain_history", v)

    @property
    def active_persona(self) -> str:
        return self.get("active_persona", "")

    @active_persona.setter
    def active_persona(self, v: str) -> None:
        self.set("active_persona", v)

    @property
    def personas_folder(self) -> Path:
        raw = self.get("personas_folder", "personas")
        p = Path(raw)
        if not p.is_absolute():
            p = Path(__file__).parent.parent / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def hotkey_toggle_visibility(self) -> str:
        return self.get("hotkey_toggle_visibility", "<ctrl>+<shift>+h")

    @property
    def hotkey_one_shot(self) -> str:
        return self.get("hotkey_one_shot", "<ctrl>+<shift>+<space>")

    @property
    def hide_dock_icon(self) -> bool:
        return bool(self.get("hide_dock_icon", True))

    @hide_dock_icon.setter
    def hide_dock_icon(self, v: bool) -> None:
        self.set("hide_dock_icon", v)

    @property
    def audio_device_index(self) -> Optional[int]:
        v = self.get("audio_device_index", None)
        return int(v) if v is not None else None

    @audio_device_index.setter
    def audio_device_index(self, v: Optional[int]) -> None:
        self.set("audio_device_index", v)

    @property
    def vad_aggressiveness(self) -> int:
        return int(self.get("vad_aggressiveness", 2))

    @property
    def vad_silence_threshold_ms(self) -> int:
        return int(self.get("vad_silence_threshold_ms", 800))

    @property
    def show_transcription(self) -> bool:
        return bool(self.get("show_transcription", True))

    @show_transcription.setter
    def show_transcription(self, v: bool) -> None:
        self.set("show_transcription", v)

    @property
    def system_prompt(self) -> str:
        from config.prompts import INTERVIEW_CANDIDATE
        return self.get("system_prompt", INTERVIEW_CANDIDATE)

    @system_prompt.setter
    def system_prompt(self, v: str) -> None:
        self.set("system_prompt", v)

    @property
    def window_geometry(self) -> dict:
        return {
            "x": self.get("window_x", 100),
            "y": self.get("window_y", 100),
            "width": self.get("window_width", 480),
            "height": self.get("window_height", 600),
        }

    def save_window_geometry(self, x: int, y: int, width: int, height: int) -> None:
        self.set("window_x", x)
        self.set("window_y", y)
        self.set("window_width", width)
        self.set("window_height", height)
        self.save()


# Module-level singleton
settings = Settings()
