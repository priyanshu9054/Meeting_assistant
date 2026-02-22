"""
System tray icon using pystray.
Provides Show/Hide, Settings, and Quit menu items.
"""
from __future__ import annotations

import threading
from typing import Callable, Optional

from PIL import Image, ImageDraw


def _create_tray_icon_image(size: int = 64) -> Image.Image:
    """Create a simple teal mic icon for the tray."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Background circle
    draw.ellipse([2, 2, size - 2, size - 2], fill=(30, 215, 165, 220))

    # Mic body
    mx, my = size // 2, size // 2
    bw, bh = size // 6, size // 3
    draw.rounded_rectangle(
        [mx - bw, my - bh, mx + bw, my + bh // 3],
        radius=bw,
        fill=(255, 255, 255, 230),
    )

    # Mic stand arc (approximate with two rects)
    stand_w = 1
    draw.rectangle([mx - 1, my + bh // 3, mx + 1, my + bh // 2 + 4], fill=(255, 255, 255, 200))
    draw.rectangle([mx - bw, my + bh // 2 + 4, mx + bw, my + bh // 2 + 6], fill=(255, 255, 255, 200))

    return img


class TrayIcon:
    """
    pystray-based system tray icon.
    Runs on a daemon thread so it doesn't block Qt.
    """

    def __init__(
        self,
        on_show_hide: Callable,
        on_settings: Callable,
        on_quit: Callable,
    ):
        self._on_show_hide = on_show_hide
        self._on_settings = on_settings
        self._on_quit = on_quit
        self._icon = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        """Start the tray icon on a daemon thread."""
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._icon:
            self._icon.stop()

    def update_tooltip(self, text: str) -> None:
        if self._icon:
            self._icon.title = text

    def _run(self) -> None:
        try:
            import pystray
            from pystray import MenuItem as Item, Menu

            def on_clicked(icon, item):
                label = str(item)
                if "Show" in label or "Hide" in label:
                    self._on_show_hide()
                elif "Settings" in label:
                    self._on_settings()
                elif "Quit" in label:
                    self._on_quit()

            menu = Menu(
                Item("Show / Hide Overlay", on_clicked, default=True),
                Menu.SEPARATOR,
                Item("Settings", on_clicked),
                Menu.SEPARATOR,
                Item("Quit", on_clicked),
            )

            img = _create_tray_icon_image()
            self._icon = pystray.Icon(
                "meeting_assistant",
                img,
                "Meeting Assistant",
                menu,
            )
            self._icon.run()
        except Exception as e:
            print(f"[TrayIcon] Failed to start: {e}")
