"""
Main overlay window — transparent, always-on-top, screen-capture invisible.
Wires together audio capture, VAD, Gemini, and UI components.
"""
from __future__ import annotations

import platform
import sys
import threading
from pathlib import Path
from threading import Lock
from typing import Optional

from PyQt6.QtCore import (
    QPoint, QRect, Qt, QTimer, pyqtSignal, QMetaObject, Q_ARG
)
from PyQt6.QtGui import QColor, QCursor, QKeySequence, QMouseEvent, QPainter, QPalette
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QPushButton, QSizeGrip, QVBoxLayout, QWidget
)

from config.settings import settings
from ui.controls import AppState, ControlsWidget
from ui.response_panel import ResponsePanel


STYLESHEET = """
/* ===== Global ===== */
QWidget {
    background: transparent;
    color: #e8e8e8;
    font-family: -apple-system, 'SF Pro Text', 'Helvetica Neue', Arial, sans-serif;
    font-size: 14px;
}

/* ===== Overlay Frame ===== */
#overlayFrame {
    background: rgba(12, 14, 20, 0.92);
    border-radius: 12px;
    border: 1px solid rgba(80, 200, 160, 0.25);
}

/* ===== Title Bar ===== */
#titleBar {
    background: rgba(20, 25, 35, 0.95);
    border-top-left-radius: 12px;
    border-top-right-radius: 12px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

#titleLabel {
    color: #30d9a0;
    font-weight: 600;
    font-size: 12px;
    letter-spacing: 0.5px;
}

#opacityBtn, #settingsBtn, #closeBtn, #minimizeBtn {
    background: transparent;
    border: none;
    color: #888;
    font-size: 14px;
    border-radius: 4px;
    padding: 2px 6px;
    min-width: 24px;
}
#opacityBtn:hover { background: rgba(255,255,255,0.08); color: #bbb; }
#settingsBtn:hover { background: rgba(255,255,255,0.08); color: #bbb; }
#closeBtn:hover { background: rgba(200, 60, 60, 0.4); color: #fff; }
#minimizeBtn:hover { background: rgba(255,255,255,0.08); color: #bbb; }

/* ===== Response Browser ===== */
#responseBrowser {
    background: transparent;
    border: none;
    color: #dde8f0;
    font-size: 14px;
    line-height: 1.6;
    selection-background-color: rgba(48, 217, 160, 0.3);
}

/* ===== Transcript Label ===== */
#transcriptLabel {
    color: #888;
    font-size: 11px;
    font-style: italic;
    background: transparent;
}

/* ===== Separator ===== */
#separator {
    color: rgba(255,255,255,0.06);
    background: rgba(255,255,255,0.06);
    max-height: 1px;
}

/* ===== Status Label ===== */
#statusLabel {
    color: #666;
    font-size: 11px;
    background: transparent;
}

/* ===== Buttons ===== */
#persistentButton {
    background: rgba(48, 217, 160, 0.12);
    border: 1px solid rgba(48, 217, 160, 0.3);
    border-radius: 6px;
    color: #30d9a0;
    font-size: 12px;
    font-weight: 600;
    padding: 5px 14px;
    min-width: 70px;
}
#persistentButton:hover {
    background: rgba(48, 217, 160, 0.22);
    border-color: rgba(48, 217, 160, 0.6);
}
#persistentButton[active="true"] {
    background: rgba(48, 217, 160, 0.25);
    border-color: #30d9a0;
    color: #ffffff;
}

#oneShotButton {
    background: rgba(100, 160, 255, 0.12);
    border: 1px solid rgba(100, 160, 255, 0.3);
    border-radius: 6px;
    color: #6490ff;
    font-size: 12px;
    font-weight: 600;
    padding: 5px 14px;
}
#oneShotButton:hover {
    background: rgba(100, 160, 255, 0.22);
    border-color: rgba(100, 160, 255, 0.6);
}
#oneShotButton:disabled {
    opacity: 0.4;
}

#clearButton {
    background: transparent;
    border: 1px solid rgba(255,255,255,0.1);
    border-radius: 6px;
    color: #666;
    font-size: 12px;
    padding: 5px 10px;
}
#clearButton:hover {
    background: rgba(255,255,255,0.06);
    color: #aaa;
}

/* ===== Note Label ===== */
#noteLabel {
    color: #666;
    font-size: 11px;
    font-style: italic;
}

/* ===== Settings Dialog ===== */
QDialog {
    background: #121820;
    color: #d0d8e0;
}
QTabWidget::pane {
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 6px;
    background: rgba(20,28,40,0.8);
}
QTabBar::tab {
    background: transparent;
    color: #888;
    padding: 6px 16px;
    border-bottom: 2px solid transparent;
}
QTabBar::tab:selected {
    color: #30d9a0;
    border-bottom: 2px solid #30d9a0;
}
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {
    background: rgba(255,255,255,0.05);
    border: 1px solid rgba(255,255,255,0.1);
    border-radius: 5px;
    color: #d0d8e0;
    padding: 4px 8px;
    selection-background-color: rgba(48,217,160,0.3);
}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
    border-color: rgba(48,217,160,0.5);
}
QComboBox::drop-down { border: none; }
QComboBox QAbstractItemView {
    background: #1a2030;
    border: 1px solid rgba(255,255,255,0.1);
    color: #d0d8e0;
    selection-background-color: rgba(48,217,160,0.2);
}
QSlider::groove:horizontal {
    height: 4px;
    background: rgba(255,255,255,0.1);
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #30d9a0;
    width: 14px; height: 14px;
    border-radius: 7px;
    margin: -5px 0;
}
QSlider::sub-page:horizontal { background: #30d9a0; border-radius: 2px; }
QCheckBox { color: #c0c8d0; spacing: 6px; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border-radius: 4px;
    border: 1px solid rgba(255,255,255,0.2);
    background: transparent;
}
QCheckBox::indicator:checked { background: #30d9a0; border-color: #30d9a0; }
QLabel { color: #a0a8b0; }
QPushButton {
    background: rgba(48,217,160,0.1);
    border: 1px solid rgba(48,217,160,0.3);
    border-radius: 5px;
    color: #30d9a0;
    padding: 5px 14px;
}
QPushButton:hover { background: rgba(48,217,160,0.2); }
QDialogButtonBox QPushButton { min-width: 80px; }
QScrollBar:vertical {
    background: transparent;
    width: 6px;
    border-radius: 3px;
}
QScrollBar::handle:vertical {
    background: rgba(255,255,255,0.15);
    border-radius: 3px;
    min-height: 20px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
"""


class OverlayWindow(QMainWindow):
    """
    Main always-on-top, transparent, screen-capture-invisible overlay window.
    """

    # Qt signals for safe cross-thread UI updates
    _sig_show_transcript = pyqtSignal(str)
    _sig_show_response = pyqtSignal(str)
    _sig_show_error = pyqtSignal(str)
    _sig_reset_idle = pyqtSignal()
    _sig_set_state = pyqtSignal(AppState, str)
    
    # Streaming signals
    _sig_start_stream = pyqtSignal()
    _sig_append_chunk = pyqtSignal(str)
    _sig_finish_stream = pyqtSignal()

    def __init__(self):
        super().__init__()

        # Pipeline components (lazy init)
        self._audio_capture = None
        self._vad_processor = None
        self._gemini_client = None
        self._prompt_builder = None
        self._pdf_loader = None
        self._tray = None

        self._one_shot_active = False
        self._persistent_active = False
        self._drag_pos: Optional[QPoint] = None
        self._pipeline_lock = Lock()  # Guards start/stop from concurrent threads

        self._setup_window_flags()
        self._setup_ui()
        self._apply_stealth()
        self._apply_settings()
        self._connect_signals()
        self._init_pipeline()

    # ------------------------------------------------------------------
    # Window setup
    # ------------------------------------------------------------------

    def _setup_window_flags(self):
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool  # Excludes from taskbar/dock
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

    def _setup_ui(self):
        self.setWindowTitle("Meeting Assistant")

        # Central widget
        central = QWidget()
        self.setCentralWidget(central)

        outer_layout = QVBoxLayout(central)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        # Main frame (dark glass effect)
        self._frame = QFrame()
        self._frame.setObjectName("overlayFrame")
        outer_layout.addWidget(self._frame)

        frame_layout = QVBoxLayout(self._frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)
        frame_layout.setSpacing(0)

        # Title bar
        frame_layout.addWidget(self._make_title_bar())

        # Body
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(12, 8, 12, 8)
        body_layout.setSpacing(8)

        # Response panel
        self._response_panel = ResponsePanel()
        body_layout.addWidget(self._response_panel)

        # Controls
        self._controls = ControlsWidget()
        body_layout.addWidget(self._controls)

        frame_layout.addWidget(body)

        # Resize grip
        grip = QSizeGrip(self)
        grip.setFixedSize(14, 14)
        corner = QHBoxLayout()
        corner.setContentsMargins(0, 0, 4, 4)
        corner.addStretch()
        corner.addWidget(grip)
        frame_layout.addLayout(corner)

        # Restore geometry
        g = settings.window_geometry
        self.setGeometry(g["x"], g["y"], g["width"], g["height"])

    def _make_title_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("titleBar")
        bar.setFixedHeight(36)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(4)

        # Mic icon + title
        icon = QLabel("🎙")
        icon.setFixedWidth(20)
        layout.addWidget(icon)

        title = QLabel("Meeting Assistant")
        title.setObjectName("titleLabel")
        layout.addWidget(title)

        layout.addStretch()

        # Opacity toggle button
        self._opacity_btn = QPushButton("◑")
        self._opacity_btn.setObjectName("opacityBtn")
        self._opacity_btn.setToolTip("Toggle opacity (stealth mode)")
        self._opacity_btn.clicked.connect(self._toggle_opacity)
        layout.addWidget(self._opacity_btn)

        # Settings button
        settings_btn = QPushButton("⚙")
        settings_btn.setObjectName("settingsBtn")
        settings_btn.setToolTip("Settings")
        settings_btn.clicked.connect(self._open_settings)
        layout.addWidget(settings_btn)

        # Minimize
        min_btn = QPushButton("−")
        min_btn.setObjectName("minimizeBtn")
        min_btn.clicked.connect(self.showMinimized)
        layout.addWidget(min_btn)

        # Close (hide, not quit)
        close_btn = QPushButton("✕")
        close_btn.setObjectName("closeBtn")
        close_btn.clicked.connect(self.hide)
        layout.addWidget(close_btn)

        return bar

    # ------------------------------------------------------------------
    # Stealth
    # ------------------------------------------------------------------

    def _apply_stealth(self):
        """Apply OS-level screen capture exclusion."""
        system = platform.system()
        try:
            if system == "Darwin":
                self._apply_stealth_macos()
            elif system == "Windows":
                self._apply_stealth_windows()
        except Exception as e:
            print(f"[Stealth] Could not apply screen exclusion: {e}")
            print("[Stealth] Window may appear in screen recordings.")

    def _apply_stealth_macos(self):
        """Use NSWindowSharingNone to exclude from screen capture."""
        try:
            from AppKit import NSApp
            import objc

            NSWindowSharingNone = 0
            win_id = int(self.winId())

            # Get the NSWindow from the WinId via NSApp windows list
            app = NSApp()
            if not app:
                print("[Stealth] macOS NSApp not available yet.")
                return

            found = False
            for ns_win in app.windows():
                # Some versions of PyQt/PyObjC return a long, others an int
                try:
                    if hasattr(ns_win, 'windowNumber') and int(ns_win.windowNumber()) == win_id:
                        ns_win.setSharingType_(NSWindowSharingNone)
                        print(f"[Stealth] macOS NSWindowSharingNone applied to {win_id} ✓")
                        found = True
                        break
                except (AttributeError, TypeError):
                    continue

            if not found:
                # Fallback: application's active window
                front = app.keyWindow() or app.mainWindow()
                if front:
                    front.setSharingType_(NSWindowSharingNone)
                    print("[Stealth] macOS NSWindowSharingNone applied to fall-back window ✓")
                else:
                    print("[Stealth] macOS could not find specific window to apply sharing type.")
        except ImportError:
            print("[Stealth] pyobjc not available. Install: pip install pyobjc-framework-Cocoa")
        except Exception as e:
            print(f"[Stealth] macOS stealth error: {e}")

    def _apply_stealth_windows(self):
        """Use SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE) on Windows."""
        import ctypes
        hwnd = int(self.winId())
        WDA_EXCLUDEFROMCAPTURE = 0x00000011
        result = ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE)
        if result:
            print("[Stealth] Windows WDA_EXCLUDEFROMCAPTURE applied ✓")
        else:
            print(f"[Stealth] Windows SetWindowDisplayAffinity failed: {ctypes.GetLastError()}")

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------

    def _apply_settings(self):
        self.setWindowOpacity(settings.opacity)
        self._response_panel.set_font_size(settings.font_size)
        self._response_panel.set_maintain_history(settings.maintain_history)
        self._response_panel.set_auto_clear_seconds(settings.auto_clear_seconds)
        self.setStyleSheet(STYLESHEET)

    def _open_settings(self):
        from ui.settings_dialog import SettingsDialog
        dlg = SettingsDialog(pdf_loader=self._pdf_loader, parent=self)
        dlg.setStyleSheet(STYLESHEET)
        dlg.settings_changed.connect(self._on_settings_changed)
        dlg.exec()

    def _on_settings_changed(self):
        """Re-apply settings and reinitialize pipeline components if needed."""
        settings.reload()
        self._apply_settings()
        # Reinitialize Gemini client and PDF loader with updated settings
        self._init_pipeline()

    # ------------------------------------------------------------------
    # Pipeline
    # ------------------------------------------------------------------

    def _init_pipeline(self):
        """Initialize or reinitialize the AI pipeline."""
        from gemini.client import GeminiClient
        from gemini.prompt_builder import PromptBuilder
        from gemini.pdf_loader import PDFLoader

        # PDF loader
        if self._pdf_loader is None:
            self._pdf_loader = PDFLoader(settings.personas_folder)
        else:
            self._pdf_loader._folder = settings.personas_folder

        # Persona context
        persona_context = ""
        if settings.active_persona:
            try:
                persona_context = self._pdf_loader.load_selected(settings.active_persona)
            except Exception as e:
                print(f"[Pipeline] PDF load error: {e}")

        # Prompt builder
        if self._prompt_builder is None:
            self._prompt_builder = PromptBuilder(
                system_prompt=settings.system_prompt,
                persona_context=persona_context,
            )
        else:
            self._prompt_builder.update_system_prompt(settings.system_prompt)
            self._prompt_builder.update_persona_context(persona_context)

        # Gemini client
        if settings.api_key:
            try:
                if self._gemini_client is None:
                    self._gemini_client = GeminiClient(
                        api_key=settings.api_key,
                        model=settings.model,
                    )
                else:
                    self._gemini_client.reconfigure(
                        api_key=settings.api_key,
                        model=settings.model,
                    )
            except Exception as e:
                print(f"[Pipeline] Gemini init error: {e}")
                self._gemini_client = None
        else:
            self._gemini_client = None

    def _start_audio_pipeline(self):
        """Start audio capture and VAD."""
        from audio.capture import AudioCapture
        from audio.vad import VADProcessor

        with self._pipeline_lock:
            if self._audio_capture:
                self._audio_capture.stop()

            self._audio_capture = AudioCapture(
                device_index=settings.audio_device_index
            )
            self._vad_processor = VADProcessor(
                on_speech_segment=self._on_speech_segment,
                aggressiveness=settings.vad_aggressiveness,
                silence_threshold_ms=settings.vad_silence_threshold_ms,
            )

            # Start reading from audio capture and feeding VAD
            self._audio_capture.start()
            self._feed_thread = threading.Thread(
                target=self._audio_feed_loop, daemon=True
            )
            self._feed_thread.start()

    def _stop_audio_pipeline(self):
        with self._pipeline_lock:
            capture = self._audio_capture
            self._audio_capture = None
            vad = self._vad_processor
            self._vad_processor = None
        # Stop outside the lock so we don't deadlock if capture.stop() blocks
        if capture:
            capture.stop()
        if vad:
            vad.reset()

    def _audio_feed_loop(self):
        """Continuously read frames from capture and feed to VAD."""
        while self._audio_capture and (self._persistent_active or self._one_shot_active):
            frame = self._audio_capture.get_frame(timeout=0.3)
            if frame and self._vad_processor:
                self._vad_processor.feed(frame)

    # ------------------------------------------------------------------
    # Speech → AI pipeline
    # ------------------------------------------------------------------

    def _on_speech_segment(self, pcm_bytes: bytes):
        """Called on a worker thread when VAD detects a complete speech segment."""
        from audio.transcriber import save_wav, pcm_to_wav
        import tempfile, os

        # One-shot: disable further processing immediately
        if self._one_shot_active:
            self._one_shot_active = False
            self._stop_audio_pipeline()

        self._sig_set_state.emit(AppState.TRANSCRIBING, "Transcribing…")

        # Build WAV
        wav_bytes = pcm_to_wav(pcm_bytes)

        if self._gemini_client is None:
            self._sig_show_error.emit(
                "No Gemini API key set. Go to ⚙ Settings → General → Gemini API Key."
            )
            self._sig_reset_idle.emit()
            return

        try:
            self._sig_set_state.emit(AppState.GENERATING, "Generating response…")

            prompt = self._prompt_builder.build_combined(wav_bytes)
            
            # Use streaming for faster response appearance
            self._sig_start_stream.emit()
            
            full_raw = []
            for chunk in self._gemini_client.generate_with_audio_stream(prompt, wav_bytes):
                full_raw.append(chunk)
                self._sig_append_chunk.emit(chunk)
            
            self._sig_finish_stream.emit()
            
            # Now parse for transcript (Gemini usually puts it at the start)
            raw_text = "".join(full_raw)
            transcript, _ = self._prompt_builder.parse_combined_response(raw_text)

            if settings.show_transcription and transcript:
                self._sig_show_transcript.emit(transcript)

        except Exception as e:
            self._sig_show_error.emit(f"Error: {e}")
        finally:
            if not self._persistent_active:
                self._sig_reset_idle.emit()
            else:
                self._sig_set_state.emit(AppState.LISTENING, "Listening…")

    # ------------------------------------------------------------------
    # Signal connections
    # ------------------------------------------------------------------

    def _connect_signals(self):
        self._sig_show_transcript.connect(self._response_panel.show_transcript)
        self._sig_show_response.connect(self._response_panel.show_response)
        self._sig_show_error.connect(self._response_panel.show_error)
        self._sig_reset_idle.connect(self._controls.reset_to_idle)
        self._sig_set_state.connect(self._controls.set_state)

        # Connect streaming signals
        self._sig_start_stream.connect(self._response_panel.start_streaming)
        self._sig_append_chunk.connect(self._response_panel.append_stream_chunk)
        self._sig_finish_stream.connect(self._response_panel.finish_streaming)

        self._controls.persistent_toggled.connect(self._on_persistent_toggled)
        self._controls.one_shot_requested.connect(self._on_one_shot_requested)
        self._controls.clear_requested.connect(self._response_panel.clear)

    def _on_persistent_toggled(self, active: bool):
        self._persistent_active = active
        if active:
            self._response_panel.show_status("🎙 Listening for questions…")
            self._start_audio_pipeline()
        else:
            self._stop_audio_pipeline()

    def _on_one_shot_requested(self):
        if self._one_shot_active:
            return
        self._one_shot_active = True
        self._controls.set_state(AppState.LISTENING, "Listening for one question…")
        self._response_panel.show_status("🎙 Ready — speak now…")
        self._start_audio_pipeline()

    # ------------------------------------------------------------------
    # Hotkeys (called from main.py via pynput)
    # ------------------------------------------------------------------

    def toggle_visibility(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()
            self._apply_stealth()  # Re-apply stealth after show

    def trigger_one_shot(self):
        if not self.isVisible():
            self.show()
        self._on_one_shot_requested()

    # ------------------------------------------------------------------
    # Opacity stealth toggle
    # ------------------------------------------------------------------

    def _toggle_opacity(self):
        current = settings.opacity
        if current > 0.3:
            self.setWindowOpacity(0.15)
            self._opacity_btn.setToolTip("Restore opacity")
        else:
            self.setWindowOpacity(settings.opacity)
            self._opacity_btn.setToolTip("Toggle stealth opacity")

    # ------------------------------------------------------------------
    # Draggable window
    # ------------------------------------------------------------------

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._drag_pos = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def closeEvent(self, event):
        """Save geometry on close."""
        g = self.geometry()
        settings.save_window_geometry(g.x(), g.y(), g.width(), g.height())
        self._stop_audio_pipeline()
        if self._tray:
            self._tray.stop()
        event.accept()
