"""
Meeting Assistant — main entry point.
Initializes the Qt application, overlay window, system tray, and global hotkeys.
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

# Ensure project root is on sys.path
ROOT = Path(__file__).parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QMessageBox

# Monkeypatch six mapping for pystray if missing
# This must happen as early as possible
try:
    import sys as _sys
    import types as _types
    try:
        import six
    except ImportError:
        six = _types.ModuleType("six")
        _sys.modules["six"] = six
    
    if not hasattr(six, "moves"):
        six.moves = _types.ModuleType("moves")
        # Also try to satisfy direct 'from six.moves import ...'
        _sys.modules["six.moves"] = six.moves
except Exception as e:
    print(f"[Core] Patching error: {e}")

from config.settings import settings


def _register_hotkeys(overlay):
    """Register global hotkeys using pynput. Runs on a daemon thread."""
    try:
        from pynput import keyboard

        toggle_combo = _parse_hotkey(settings.hotkey_toggle_visibility)
        oneshot_combo = _parse_hotkey(settings.hotkey_one_shot)

        def on_activate_toggle():
            QTimer.singleShot(0, overlay.toggle_visibility)

        def on_activate_oneshot():
            QTimer.singleShot(0, overlay.trigger_one_shot)

        hotkey_map = {}
        if toggle_combo:
            hotkey_map[toggle_combo] = on_activate_toggle
        if oneshot_combo:
            hotkey_map[oneshot_combo] = on_activate_oneshot

        with keyboard.GlobalHotKeys(hotkey_map) as h:
            h.join()
    except ImportError:
        print("[Hotkeys] pynput not installed. Global hotkeys disabled.")
    except Exception as e:
        print(f"[Hotkeys] Error: {e}")


def _parse_hotkey(combo_str: str) -> str:
    """Normalize hotkey string for pynput GlobalHotKeys."""
    # pynput format: '<ctrl>+<shift>+h'
    # The user might have just 'space' or 'ctrl+shift+space'
    res = combo_str.strip().lower()
    
    # Split by + used in config and process each part
    parts = res.split("+")
    new_parts = []
    for p in parts:
        p = p.strip()
        # Remove existing brackets to normalize
        if p.startswith("<") and p.endswith(">"):
            p = p[1:-1]
            
        # Add brackets back for special keys pynput expects with brackets
        # pynput expects <ctrl>, <shift>, <alt>, <cmd>, <space>, <enter>, etc.
        special = ["ctrl", "shift", "alt", "cmd", "space", "enter", "tab", "esc", "backspace"]
        if p in special:
            new_parts.append(f"<{p}>")
        else:
            new_parts.append(p)
            
    return "+".join(new_parts)


def main():
    # High DPI support
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        __import__("PyQt6.QtCore", fromlist=["Qt"]).Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("Meeting Assistant")
    app.setApplicationDisplayName("Meeting Assistant")
    app.setQuitOnLastWindowClosed(False)  # Keep alive when overlay is hidden

    # Hide Dock icon on macOS if configured
    if sys.platform == "darwin" and settings.hide_dock_icon:
        try:
            # Setting this hides the Dock icon and prevents the app 
            # from showing up in the Cmd+Tab switcher.
            from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
            ns_app = NSApplication.sharedApplication()
            ns_app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
            print("[Core] macOS Dock icon hidden (Accessory mode)")
        except Exception as e:
            print(f"[Core] Failed to hide Dock icon: {e}")

    # Create overlay window
    from ui.overlay import OverlayWindow
    overlay = OverlayWindow()
    overlay.show()

    # System tray
    try:
        from ui.tray import TrayIcon

        def _show_settings():
            QTimer.singleShot(0, overlay._open_settings)

        def _quit():
            overlay.close()
            app.quit()

        tray = TrayIcon(
            on_show_hide=lambda: QTimer.singleShot(0, overlay.toggle_visibility),
            on_settings=_show_settings,
            on_quit=_quit,
        )
        tray.start()
        overlay._tray = tray
    except Exception as e:
        print(f"[Tray] Could not start tray icon: {e}")

    # Global hotkeys (daemon thread — won't block Qt event loop)
    hotkey_thread = threading.Thread(
        target=_register_hotkeys, args=(overlay,), daemon=True
    )
    hotkey_thread.start()

    # Show a welcome message if no API key is set
    if not settings.api_key:
        QTimer.singleShot(800, lambda: _show_api_key_nag(overlay))

    sys.exit(app.exec())


def _show_api_key_nag(overlay):
    from PyQt6.QtWidgets import QMessageBox
    msg = QMessageBox(overlay)
    msg.setWindowTitle("Setup Required")
    msg.setText(
        "<b>Gemini API Key Not Set</b><br><br>"
        "Open <b>⚙ Settings → General</b> and enter your Gemini API key, "
        "or create a <code>.env</code> file with:<br>"
        "<code>GEMINI_API_KEY=your_key_here</code>"
    )
    msg.setIcon(QMessageBox.Icon.Information)
    msg.exec()


if __name__ == "__main__":
    main()
