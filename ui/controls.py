"""
Controls — Persistent (toggle) and One-Shot buttons with status indicator.
"""
from __future__ import annotations

from enum import Enum, auto

from PyQt6.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QRadialGradient
from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget
)


class AppState(Enum):
    IDLE = auto()
    LISTENING = auto()
    TRANSCRIBING = auto()
    GENERATING = auto()
    ERROR = auto()


# State → (color hex, label)
STATE_COLORS = {
    AppState.IDLE: ("#555555", "Idle"),
    AppState.LISTENING: ("#4fc3f7", "Listening…"),
    AppState.TRANSCRIBING: ("#ffd54f", "Transcribing…"),
    AppState.GENERATING: ("#ce93d8", "Generating…"),
    AppState.ERROR: ("#ef9a9a", "Error"),
}


class StatusDot(QWidget):
    """Animated pulsing dot that reflects the current app state."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = AppState.IDLE
        self._pulse = 0.0
        self._pulse_dir = 1
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(40)
        self.setFixedSize(14, 14)

    def set_state(self, state: AppState):
        self._state = state

    def _tick(self):
        if self._state in (AppState.LISTENING, AppState.GENERATING):
            self._pulse += 0.08 * self._pulse_dir
            if self._pulse >= 1.0 or self._pulse <= 0.0:
                self._pulse_dir *= -1
        else:
            self._pulse = 0.0
        self.update()

    def paintEvent(self, event):
        color_hex, _ = STATE_COLORS[self._state]
        base = QColor(color_hex)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.width() / 2
        cx, cy = r, r

        if self._state in (AppState.LISTENING, AppState.GENERATING):
            glow_radius = r + self._pulse * 3
            grad = QRadialGradient(cx, cy, glow_radius)
            glow = QColor(base)
            glow.setAlpha(80)
            grad.setColorAt(0, glow)
            grad.setColorAt(1, QColor(0, 0, 0, 0))
            painter.setBrush(grad)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(0, 0, self.width(), self.height())

        painter.setBrush(base)
        painter.setPen(Qt.PenStyle.NoPen)
        margin = 2
        painter.drawEllipse(int(margin), int(margin),
                            int(self.width() - 2 * margin),
                            int(self.height() - 2 * margin))
        painter.end()


class ControlsWidget(QWidget):
    """
    Persistent (toggle) + One-Shot buttons with a status dot.
    Emits signals so the main window can wire up audio logic.
    """

    persistent_toggled = pyqtSignal(bool)   # True = start, False = stop
    one_shot_requested = pyqtSignal()
    clear_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = AppState.IDLE
        self._persistent_active = False
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Status dot
        self._dot = StatusDot(self)
        layout.addWidget(self._dot)

        # Status label
        self._status_label = QLabel("Ready")
        self._status_label.setObjectName("statusLabel")
        layout.addWidget(self._status_label)

        layout.addStretch()

        # Clear button
        self._clear_btn = QPushButton("✕ Clear")
        self._clear_btn.setObjectName("clearButton")
        self._clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_btn.clicked.connect(self.clear_requested)
        layout.addWidget(self._clear_btn)

        # One-Shot button
        self._one_shot_btn = QPushButton("⚡ One-Shot")
        self._one_shot_btn.setObjectName("oneShotButton")
        self._one_shot_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._one_shot_btn.clicked.connect(self._on_one_shot_clicked)
        layout.addWidget(self._one_shot_btn)

        # Persistent button
        self._persistent_btn = QPushButton("● Listen")
        self._persistent_btn.setObjectName("persistentButton")
        self._persistent_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._persistent_btn.setCheckable(True)
        self._persistent_btn.clicked.connect(self._on_persistent_clicked)
        layout.addWidget(self._persistent_btn)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_state(self, state: AppState, message: str = "") -> None:
        self._state = state
        self._dot.set_state(state)
        color_hex, default_label = STATE_COLORS[state]
        self._status_label.setText(message or default_label)

        # Disable buttons while processing
        busy = state in (AppState.TRANSCRIBING, AppState.GENERATING)
        self._one_shot_btn.setEnabled(not busy)

        # Style the persistent button based on active state
        if self._persistent_active:
            self._persistent_btn.setText("■ Stop")
            self._persistent_btn.setProperty("active", True)
        else:
            self._persistent_btn.setText("● Listen")
            self._persistent_btn.setProperty("active", False)
        self._persistent_btn.style().unpolish(self._persistent_btn)
        self._persistent_btn.style().polish(self._persistent_btn)

    def reset_to_idle(self) -> None:
        self._persistent_active = False
        self._persistent_btn.setChecked(False)
        self.set_state(AppState.IDLE)

    def set_one_shot_enabled(self, enabled: bool) -> None:
        self._one_shot_btn.setEnabled(enabled)

    # ------------------------------------------------------------------
    # Handlers
    # ------------------------------------------------------------------

    def _on_persistent_clicked(self, checked: bool):
        self._persistent_active = checked
        self.persistent_toggled.emit(checked)
        if checked:
            self.set_state(AppState.LISTENING)
            self._persistent_btn.setText("■ Stop")
        else:
            self.set_state(AppState.IDLE)
            self._persistent_btn.setText("● Listen")

    def _on_one_shot_clicked(self):
        self.one_shot_requested.emit()
