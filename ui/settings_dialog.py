"""
Settings dialog — multi-tab configuration UI.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QFrame, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QPlainTextEdit, QPushButton, QSlider, QSpinBox, QTabWidget,
    QVBoxLayout, QWidget
)

from config.settings import settings
from config.prompts import DEFAULT_PERSONAS


class SettingsDialog(QDialog):
    """
    Multi-tab settings dialog.
    Emits settings_changed when the user saves.
    """

    settings_changed = pyqtSignal()

    def __init__(self, pdf_loader=None, parent=None):
        super().__init__(parent)
        self._pdf_loader = pdf_loader
        self.setWindowTitle("Meeting Assistant — Settings")
        self.setMinimumWidth(520)
        self.setModal(True)
        self._setup_ui()
        self._load_values()

    # ------------------------------------------------------------------
    # UI setup
    # ------------------------------------------------------------------

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)

        # Tabs
        tabs = QTabWidget()
        tabs.addTab(self._make_general_tab(), "⚙ General")
        tabs.addTab(self._make_audio_tab(), "🎙 Audio")
        tabs.addTab(self._make_persona_tab(), "👤 Persona")
        tabs.addTab(self._make_prompt_tab(), "📝 Prompt")
        tabs.addTab(self._make_hotkeys_tab(), "⌨ Hotkeys")
        main_layout.addWidget(tabs)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        main_layout.addWidget(buttons)

    def _make_general_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setSpacing(12)

        # API Key
        self._api_key_edit = QLineEdit()
        self._api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._api_key_edit.setPlaceholderText("AIza... (or set GEMINI_API_KEY in .env)")
        show_key_btn = QPushButton("👁")
        show_key_btn.setFixedWidth(32)
        show_key_btn.setCheckable(True)
        show_key_btn.toggled.connect(
            lambda checked: self._api_key_edit.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        key_row = QHBoxLayout()
        key_row.addWidget(self._api_key_edit)
        key_row.addWidget(show_key_btn)
        form.addRow("Gemini API Key:", key_row)

        # Model
        self._model_combo = QComboBox()
        self._model_combo.addItems([
            "gemini-3-flash-preview",
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemma-3-27b-it",
        ])
        form.addRow("Model:", self._model_combo)

        # Opacity
        opacity_row = QHBoxLayout()
        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(10, 100)
        self._opacity_slider.setTickInterval(10)
        self._opacity_label = QLabel("85%")
        self._opacity_slider.valueChanged.connect(
            lambda v: self._opacity_label.setText(f"{v}%")
        )
        opacity_row.addWidget(self._opacity_slider)
        opacity_row.addWidget(self._opacity_label)
        form.addRow("Window Opacity:", opacity_row)

        # Font size
        self._font_size_spin = QSpinBox()
        self._font_size_spin.setRange(8, 28)
        form.addRow("Response Font Size:", self._font_size_spin)

        # Auto-clear
        self._auto_clear_spin = QSpinBox()
        self._auto_clear_spin.setRange(0, 300)
        self._auto_clear_spin.setSuffix(" sec (0 = never)")
        form.addRow("Auto-clear After:", self._auto_clear_spin)

        # Show transcription
        self._show_transcript_cb = QCheckBox("Show live transcription")
        form.addRow("", self._show_transcript_cb)

        # Maintain history
        self._maintain_history_cb = QCheckBox("Maintain chat history")
        form.addRow("", self._maintain_history_cb)

        # Hide Dock Icon (macOS only)
        import sys
        if sys.platform == "darwin":
            self._hide_dock_cb = QCheckBox("Hide Dock Icon (macOS)")
            self._hide_dock_cb.setToolTip("Hiding the Dock icon also removes the app from the Cmd+Tab switcher.")
            form.addRow("", self._hide_dock_cb)
        else:
            self._hide_dock_cb = None

        return w

    def _make_audio_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setSpacing(12)

        self._device_combo = QComboBox()
        self._refresh_devices()
        refresh_btn = QPushButton("↺ Refresh")
        refresh_btn.clicked.connect(self._refresh_devices)
        dev_row = QHBoxLayout()
        dev_row.addWidget(self._device_combo, 1)
        dev_row.addWidget(refresh_btn)
        form.addRow("Input Device:", dev_row)

        vad_row = QHBoxLayout()
        self._vad_slider = QSlider(Qt.Orientation.Horizontal)
        self._vad_slider.setRange(0, 3)
        self._vad_label = QLabel("2")
        self._vad_slider.valueChanged.connect(lambda v: self._vad_label.setText(str(v)))
        vad_row.addWidget(self._vad_slider)
        vad_row.addWidget(self._vad_label)
        form.addRow("VAD Aggressiveness (0-3):", vad_row)

        self._silence_spin = QSpinBox()
        self._silence_spin.setRange(200, 3000)
        self._silence_spin.setSingleStep(100)
        self._silence_spin.setSuffix(" ms")
        form.addRow("Silence Threshold:", self._silence_spin)

        note = QLabel(
            "ℹ System audio capture on macOS requires BlackHole or Loopback.\n"
            "Select your virtual audio device above to capture meeting audio."
        )
        note.setObjectName("noteLabel")
        note.setWordWrap(True)
        form.addRow(note)

        return w

    def _make_persona_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(10)

        # Folder picker
        folder_row = QHBoxLayout()
        self._personas_folder_edit = QLineEdit()
        self._personas_folder_edit.setReadOnly(True)
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse_personas_folder)
        folder_row.addWidget(QLabel("Personas Folder:"))
        folder_row.addWidget(self._personas_folder_edit, 1)
        folder_row.addWidget(browse_btn)
        layout.addLayout(folder_row)

        # PDF selector
        pdf_row = QHBoxLayout()
        pdf_row.addWidget(QLabel("Active PDF:"))
        self._pdf_combo = QComboBox()
        self._pdf_combo.addItem("None (use system prompt only)", "")
        pdf_row.addWidget(self._pdf_combo, 1)
        refresh_pdf_btn = QPushButton("↺")
        refresh_pdf_btn.setFixedWidth(32)
        refresh_pdf_btn.clicked.connect(self._refresh_pdfs)
        pdf_row.addWidget(refresh_pdf_btn)
        layout.addLayout(pdf_row)

        # Preview
        preview_label = QLabel("PDF Content Preview:")
        layout.addWidget(preview_label)
        self._pdf_preview = QPlainTextEdit()
        self._pdf_preview.setReadOnly(True)
        self._pdf_preview.setPlaceholderText(
            "Select a PDF above to preview its extracted text…"
        )
        layout.addWidget(self._pdf_preview)

        self._pdf_combo.currentIndexChanged.connect(self._on_pdf_changed)

        return w

    def _make_prompt_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(8)

        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("Load Preset:"))
        self._preset_combo = QComboBox()
        self._preset_combo.addItems(list(DEFAULT_PERSONAS.keys()))
        load_btn = QPushButton("Load")
        load_btn.clicked.connect(self._load_preset_prompt)
        preset_row.addWidget(self._preset_combo, 1)
        preset_row.addWidget(load_btn)
        layout.addLayout(preset_row)

        layout.addWidget(QLabel("System Prompt:"))
        self._prompt_edit = QPlainTextEdit()
        self._prompt_edit.setPlaceholderText("Enter your system prompt here…")
        layout.addWidget(self._prompt_edit)

        return w

    def _make_hotkeys_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setSpacing(12)

        form.addRow(
            "Toggle Visibility:",
            QLabel(settings.hotkey_toggle_visibility.replace("<", "").replace(">", "").upper())
        )
        form.addRow(
            "One-Shot Listen:",
            QLabel(settings.hotkey_one_shot.replace("<", "").replace(">", "").upper())
        )
        note = QLabel(
            "Hotkey customization: edit hotkeys directly in config/config.json\n"
            "using pynput key string format, e.g. '<ctrl>+<shift>+h'"
        )
        note.setObjectName("noteLabel")
        note.setWordWrap(True)
        form.addRow(note)

        return w

    # ------------------------------------------------------------------
    # Load / Save
    # ------------------------------------------------------------------

    def _load_values(self):
        self._api_key_edit.setText(settings.get("api_key", ""))
        idx = self._model_combo.findText(settings.model)
        if idx >= 0:
            self._model_combo.setCurrentIndex(idx)
        self._opacity_slider.setValue(int(settings.opacity * 100))
        self._font_size_spin.setValue(settings.font_size)
        self._auto_clear_spin.setValue(settings.auto_clear_seconds)
        self._show_transcript_cb.setChecked(settings.show_transcription)
        self._maintain_history_cb.setChecked(settings.maintain_history)
        if self._hide_dock_cb:
            self._hide_dock_cb.setChecked(settings.hide_dock_icon)
        self._vad_slider.setValue(settings.vad_aggressiveness)
        self._silence_spin.setValue(settings.vad_silence_threshold_ms)
        self._personas_folder_edit.setText(str(settings.personas_folder))
        self._prompt_edit.setPlainText(settings.system_prompt)
        self._refresh_pdfs()
        self._select_active_pdf()

    def _save(self):
        settings.set("api_key", self._api_key_edit.text().strip())
        settings.set("model", self._model_combo.currentText())
        settings.opacity = self._opacity_slider.value() / 100.0
        settings.font_size = self._font_size_spin.value()
        settings.auto_clear_seconds = self._auto_clear_spin.value()
        settings.show_transcription = self._show_transcript_cb.isChecked()
        settings.maintain_history = self._maintain_history_cb.isChecked()
        if self._hide_dock_cb:
            settings.hide_dock_icon = self._hide_dock_cb.isChecked()
        settings.set("vad_aggressiveness", self._vad_slider.value())
        settings.set("vad_silence_threshold_ms", self._silence_spin.value())
        settings.set("personas_folder", self._personas_folder_edit.text())

        pdf_data = self._pdf_combo.currentData()
        settings.active_persona = pdf_data or ""

        settings.system_prompt = self._prompt_edit.toPlainText().strip()
        settings.save()
        self.settings_changed.emit()
        self.accept()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _refresh_devices(self):
        from audio.capture import list_input_devices
        self._device_combo.clear()
        self._device_combo.addItem("System Default", None)
        try:
            for dev in list_input_devices():
                label = f"{'★ ' if dev['default'] else ''}{dev['name']}"
                self._device_combo.addItem(label, dev["index"])
        except Exception as e:
            print(f"[Settings] Could not list audio devices: {e}")

        # Select saved device
        saved = settings.audio_device_index
        for i in range(self._device_combo.count()):
            if self._device_combo.itemData(i) == saved:
                self._device_combo.setCurrentIndex(i)
                break

    def _refresh_pdfs(self):
        if self._pdf_loader is None:
            return
        self._pdf_combo.blockSignals(True)
        self._pdf_combo.clear()
        self._pdf_combo.addItem("None (use system prompt only)", "")
        for pdf in self._pdf_loader.list_pdfs():
            self._pdf_combo.addItem(pdf.name, str(pdf))
        self._pdf_combo.blockSignals(False)

    def _select_active_pdf(self):
        active = settings.active_persona
        for i in range(self._pdf_combo.count()):
            if self._pdf_combo.itemData(i) == active:
                self._pdf_combo.setCurrentIndex(i)
                return

    def _on_pdf_changed(self, idx: int):
        if self._pdf_loader is None:
            return
        path = self._pdf_combo.currentData()
        if path:
            try:
                text = self._pdf_loader.load_pdf(Path(path))
                self._pdf_preview.setPlainText(text[:3000] + ("…" if len(text) > 3000 else ""))
            except Exception as e:
                self._pdf_preview.setPlainText(f"Error reading PDF: {e}")
        else:
            self._pdf_preview.clear()

    def _browse_personas_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select Personas Folder",
            self._personas_folder_edit.text()
        )
        if folder:
            self._personas_folder_edit.setText(folder)
            if self._pdf_loader:
                from pathlib import Path
                self._pdf_loader._folder = Path(folder)
                self._refresh_pdfs()

    def _load_preset_prompt(self):
        name = self._preset_combo.currentText()
        prompt = DEFAULT_PERSONAS.get(name, "")
        if prompt:
            self._prompt_edit.setPlainText(prompt)
