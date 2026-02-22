"""
Response panel — animated text display for AI responses and live transcription.
"""
from __future__ import annotations

from PyQt6.QtCore import (
    QEasingCurve, QPropertyAnimation, QTimer, Qt, pyqtProperty, pyqtSignal
)
from PyQt6.QtGui import QColor, QFont, QTextCursor
from PyQt6.QtWidgets import (
    QFrame, QLabel, QSizePolicy, QTextBrowser, QVBoxLayout, QWidget
)


class ResponsePanel(QWidget):
    """
    Displays AI responses with a fade-in animation and auto-clear timer.
    Also shows an optional live transcription ticker above the response.
    """

    cleared = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._auto_clear_seconds = 60
        self._clear_timer = QTimer(self)
        self._clear_timer.setSingleShot(True)
        self._clear_timer.timeout.connect(self._auto_clear)
        self._maintain_history = False
        self._setup_ui()

    # ------------------------------------------------------------------
    # UI setup
    # ------------------------------------------------------------------

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # Transcription label
        self._transcript_label = QLabel("Listening...")
        self._transcript_label.setObjectName("transcriptLabel")
        self._transcript_label.setWordWrap(True)
        self._transcript_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self._transcript_label.hide()
        layout.addWidget(self._transcript_label)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setObjectName("separator")
        sep.hide()
        self._separator = sep
        layout.addWidget(sep)

        # Response browser
        self._response_browser = QTextBrowser()
        self._response_browser.setObjectName("responseBrowser")
        self._response_browser.setOpenExternalLinks(False)
        self._response_browser.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self._response_browser)

        # Opacity effect for fade-in
        from PyQt6.QtWidgets import QGraphicsOpacityEffect
        self._opacity_effect = QGraphicsOpacityEffect(self._response_browser)
        self._opacity_effect.setOpacity(1.0)
        self._response_browser.setGraphicsEffect(self._opacity_effect)

        self._fade_anim = QPropertyAnimation(self._opacity_effect, b"opacity")
        self._fade_anim.setDuration(400)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def show_transcript(self, text: str) -> None:
        """Update the live transcription label (shown while processing)."""
        self._transcript_label.setText(f"🎤 {text}")
        self._transcript_label.show()
        self._separator.show()

    def clear_transcript(self) -> None:
        self._transcript_label.hide()
        self._separator.hide()

    def show_response(self, text: str) -> None:
        """Display an AI response. Clears or appends based on maintain_history."""
        if not self._maintain_history:
            self._response_browser.setMarkdown(text)
            self._fade_in()
        else:
            # Append with a visual separator
            current = self._response_browser.toHtml()
            # If there's already content, add a horizontal line
            separator = "<hr style='border: 1px solid rgba(80, 200, 160, 0.15); margin: 15px 0;'>"
            if self._response_browser.toPlainText().strip():
                new_html = current + separator
                self._response_browser.setHtml(new_html)
            
            # Use append to maintain formatting and scroll
            self._response_browser.append(text)
        
        self._scroll_to_bottom()
        self._restart_clear_timer()

    def start_streaming(self) -> None:
        """Prepare for streaming response."""
        self._stream_buffer = ""
        if not self._maintain_history:
            self._response_browser.clear()
            self._fade_in()
        else:
            # Add separator if continuing history
            if self._response_browser.toPlainText().strip():
                 separator = "<hr style='border: 1px solid rgba(80, 200, 160, 0.15); margin: 15px 0;'>"
                 self._response_browser.append(separator)

    def append_stream_chunk(self, chunk: str) -> None:
        """Append a streaming chunk."""
        self._stream_buffer = getattr(self, "_stream_buffer", "") + chunk
        # During streaming, we show plain text/partial buffer
        # In history mode, we need to be careful not to overwrite older content
        if not self._maintain_history:
            self._response_browser.setPlainText(self._stream_buffer)
        else:
            # For history mode, we append chunks to the end
            # This is a bit tricky with QTextBrowser.append if we want markdown-like feel
            # Let's move the cursor to the end and insert text
            cursor = self._response_browser.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self._response_browser.setTextCursor(cursor)
            # Insert just the new chunk
            self._response_browser.insertPlainText(chunk)
            
        self._scroll_to_bottom()

    def finish_streaming(self) -> None:
        """Called when streaming is done — re-render the last part as markdown."""
        buf = getattr(self, "_stream_buffer", "")
        if not self._maintain_history:
            if buf:
                self._response_browser.setMarkdown(buf)
        else:
            # In history mode, we already inserted plain text.
            # Ideally we'd replace the last "session" of plain text with markdown
            # For simplicity, we can let it be, or better:
            # Clear the plain text we just added and append markdown
            cursor = self._response_browser.textCursor()
            # Move back by buffer length
            for _ in range(len(buf)):
                cursor.deletePreviousChar()
            self._response_browser.append(buf)  # QTextBrowser.append handles basic markdown/html
            
        self._scroll_to_bottom()
        self._restart_clear_timer()

    def show_error(self, message: str) -> None:
        """Show an error message."""
        html = f'<p style="color:#ff6b6b; font-style:italic;">⚠ {message}</p>'
        if not self._maintain_history:
            self._response_browser.setHtml(html)
            self._fade_in()
        else:
            self._response_browser.append(html)
        self._scroll_to_bottom()

    def show_status(self, message: str) -> None:
        """Show a status/placeholder message."""
        html = f'<p style="color:#888; font-style:italic;">{message}</p>'
        if not self._maintain_history:
            self._response_browser.setHtml(html)
        else:
            # Maybe don't append status to history?
            # Let's just show it in the transcript line or clear it
            pass

    def clear(self) -> None:
        self._response_browser.clear()
        self._clear_timer.stop()
        self.clear_transcript()
        self.cleared.emit()

    def set_font_size(self, size: int) -> None:
        font = self._response_browser.font()
        font.setPointSize(size)
        self._response_browser.setFont(font)

    def set_maintain_history(self, enabled: bool) -> None:
        self._maintain_history = enabled

    def set_auto_clear_seconds(self, seconds: int) -> None:
        self._auto_clear_seconds = seconds

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _fade_in(self):
        self._opacity_effect.setOpacity(0.0)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)
        self._fade_anim.start()

    def _scroll_to_bottom(self):
        scrollbar = self._response_browser.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _restart_clear_timer(self):
        if self._auto_clear_seconds > 0 and not self._maintain_history:
            self._clear_timer.start(self._auto_clear_seconds * 1000)
        else:
            self._clear_timer.stop()

    def _auto_clear(self):
        self.clear()
