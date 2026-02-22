"""
Voice Activity Detection (VAD) using webrtcvad.
Buffers audio frames and fires a callback with complete speech segments.
"""
from __future__ import annotations

import collections
import threading
from typing import Callable, Deque, Optional

import webrtcvad

from audio.capture import FRAME_DURATION_MS, FRAME_SIZE, SAMPLE_RATE


class VADProcessor:
    """
    Wraps webrtcvad to detect speech vs. silence.
    When a speech segment ends (silence_threshold_ms of silence after speech),
    the complete audio segment is emitted via the on_speech_segment callback.

    Usage:
        vad = VADProcessor(on_speech_segment=my_callback)
        vad.feed(frame_bytes)  # call for each audio frame
    """

    def __init__(
        self,
        on_speech_segment: Callable[[bytes], None],
        aggressiveness: int = 2,
        silence_threshold_ms: int = 800,
        min_speech_ms: int = 300,
    ):
        self._vad = webrtcvad.Vad(aggressiveness)
        self._on_speech_segment = on_speech_segment
        self._silence_threshold_ms = silence_threshold_ms
        self._min_speech_ms = min_speech_ms

        # Number of silent frames needed to trigger end-of-speech
        self._num_silence_frames = int(silence_threshold_ms / FRAME_DURATION_MS)
        self._min_speech_frames = int(min_speech_ms / FRAME_DURATION_MS)

        # Sliding window of recent frames for context around speech start
        self._ring_buffer: Deque[tuple[bytes, bool]] = collections.deque(
            maxlen=self._num_silence_frames
        )
        self._triggered = False
        self._voiced_frames: list[bytes] = []
        self._lock = threading.Lock()

    def feed(self, frame: bytes) -> None:
        """Feed one PCM frame (30ms of samples) into VAD."""
        if len(frame) != FRAME_SIZE * 2:
            return  # Wrong frame size

        with self._lock:
            is_speech = self._vad.is_speech(frame, SAMPLE_RATE)

            if not self._triggered:
                self._ring_buffer.append((frame, is_speech))
                num_voiced = sum(1 for _, speech in self._ring_buffer if speech)
                # Start collecting if > 70% of ring buffer is speech
                if num_voiced > 0.7 * self._ring_buffer.maxlen:
                    self._triggered = True
                    self._voiced_frames = [f for f, _ in self._ring_buffer]
                    self._ring_buffer.clear()
            else:
                self._voiced_frames.append(frame)
                self._ring_buffer.append((frame, is_speech))
                num_unvoiced = sum(1 for _, speech in self._ring_buffer if not speech)
                if num_unvoiced > 0.9 * self._ring_buffer.maxlen:
                    # End of speech detected
                    segment = b"".join(self._voiced_frames)
                    self._triggered = False
                    self._voiced_frames = []
                    self._ring_buffer.clear()
                    # Only emit if segment is long enough to be meaningful
                    if len(segment) >= self._min_speech_frames * FRAME_SIZE * 2:
                        self._emit(segment)

    def reset(self) -> None:
        """Reset state — call when stopping listening."""
        with self._lock:
            self._triggered = False
            self._voiced_frames = []
            self._ring_buffer.clear()

    def _emit(self, segment: bytes) -> None:
        """Emit a completed speech segment on a new thread to avoid blocking."""
        t = threading.Thread(target=self._on_speech_segment, args=(segment,), daemon=True)
        t.start()
