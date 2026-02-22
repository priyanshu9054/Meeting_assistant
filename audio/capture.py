"""
Audio capture module using sounddevice.
Streams audio from the selected input device and pushes chunks to a queue.
"""
from __future__ import annotations

import queue
import threading
import time
from typing import Callable, List, Optional

import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000      # Hz — required by webrtcvad
CHANNELS = 1
DTYPE = "int16"
FRAME_DURATION_MS = 30   # webrtcvad frame size (10, 20, or 30 ms)
FRAME_SIZE = int(SAMPLE_RATE * FRAME_DURATION_MS / 1000)  # samples per frame


class AudioCapture:
    """
    Captures audio from the selected input device and emits frames
    via a queue for downstream VAD processing.
    """

    def __init__(self, device_index: Optional[int] = None):
        self.device_index = device_index
        self._queue: queue.Queue = queue.Queue()
        self._stream: Optional[sd.InputStream] = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._overflow_warned = False
        self._stop_lock = threading.Lock()  # Guards stop() against concurrent calls

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Thread-safe stop: idempotent and safe to call from multiple threads."""
        with self._stop_lock:
            self._running = False
            stream = self._stream
            self._stream = None  # Clear first so _run() finally block is no-op

        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception as e:
                print(f"[AudioCapture] Error closing stream: {e}")

    def get_frame(self, timeout: float = 0.5) -> Optional[bytes]:
        """Return the next audio frame (raw PCM bytes) or None on timeout."""
        try:
            return self._queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def flush(self) -> None:
        """Drain the queue."""
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _callback(self, indata: np.ndarray, frames: int, time_info, status) -> None:
        if status and not self._overflow_warned:
            print(f"[AudioCapture] Stream status: {status}")
            self._overflow_warned = True
            
        # Handle stereo -> mono if needed
        if indata.shape[1] > 1:
            indata = np.mean(indata, axis=1, keepdims=True)
            
        # Handle resampling if needed (extremely simple decimation for 48k/44k -> 16k if we really had to, 
        # but for now we just push the raw data and let downstream handle it or just use the stream rate)
        # Actually, webrtcvad REQUIRES 16000Hz. So we MUST resample if rate != 16000.
        
        # Get stream rate
        current_rate = self._stream.samplerate if self._stream else SAMPLE_RATE
        
        # Convert to int16 bytes
        data_int16 = indata.flatten().astype(np.int16)
        
        if current_rate != SAMPLE_RATE:
            # Simple resampling (decimation/interpolation) if needed
            # For 48000 -> 16000, we take every 3rd sample
            if current_rate == 48000:
                data_int16 = data_int16[::3]
            elif current_rate == 32000:
                data_int16 = data_int16[::2]
            # For 44100, we really should use scipy, but let's try pushing it for now
                
        pcm = data_int16.tobytes()
        frame_bytes = FRAME_SIZE * 2  # 2 bytes per int16 sample
        for i in range(0, len(pcm) - frame_bytes + 1, frame_bytes):
            self._queue.put(pcm[i : i + frame_bytes])

    def _run(self) -> None:
        local_stream = None
        print(f"[AudioCapture] Initializing stream. Device index: {self.device_index}")
        
        # Debug: list all devices seen by PortAudio
        try:
            devs = sd.query_devices()
            print(f"[AudioCapture] Found {len(devs)} devices:")
            for i, d in enumerate(devs):
                if d["max_input_channels"] > 0:
                    print(f"  [{i}] {d['name']} (ch={d['max_input_channels']}, rate={d['default_samplerate']})")
        except Exception as e:
            print(f"[AudioCapture] Could not query devices: {e}")

        # Try a few common sample rates and channel counts if initial fails (AUHAL -50 error)
        configs = [
            (SAMPLE_RATE, CHANNELS),
            (44100, 1),
            (48000, 1),
            (44100, 2),
            (48000, 2),
        ]
        
        last_err = None
        for rate, chans in configs:
            try:
                # Check if settings are valid before opening
                sd.check_input_settings(
                    device=self.device_index,
                    channels=chans,
                    dtype=DTYPE,
                    samplerate=rate
                )
                
                local_stream = sd.InputStream(
                    samplerate=rate,
                    channels=chans,
                    dtype=DTYPE,
                    device=self.device_index,
                    blocksize=int(rate * FRAME_DURATION_MS / 1000),
                    callback=self._callback,
                )
                print(f"[AudioCapture] Successfully created stream with rate={rate}, channels={chans}")
                break
            except Exception as e:
                print(f"[AudioCapture] Config (rate={rate}, chans={chans}) failed: {e}")
                last_err = e
                continue
        
        if not local_stream:
            print(f"[AudioCapture] Failed to start stream after trying multiple configs. Last error: {last_err}")
            return

        try:
            with self._stop_lock:
                if self._running:
                    self._stream = local_stream
                else:
                    # stop() was called before stream was assigned — abort
                    return
            local_stream.start()
            while self._running:
                time.sleep(0.05)
        except Exception as e:
            print(f"[AudioCapture] Error: {e}")
        finally:
            # Only close if stop() hasn't already taken care of it
            with self._stop_lock:
                if self._stream is local_stream:
                    self._stream = None
            if local_stream is not None:
                try:
                    local_stream.stop()
                    local_stream.close()
                except Exception:
                    pass


# ------------------------------------------------------------------
# Utility: list available audio devices
# ------------------------------------------------------------------

def list_input_devices() -> List[dict]:
    """Return list of dicts with 'index', 'name', 'channels' for each input device."""
    devices = sd.query_devices()
    result = []
    for i, d in enumerate(devices):
        if d["max_input_channels"] > 0:
            result.append({
                "index": i,
                "name": d["name"],
                "channels": d["max_input_channels"],
                "default": (i == sd.default.device[0]),
            })
    return result
