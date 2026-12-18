"""
Audio Capture Module using Windows WASAPI Loopback (soundcard).
Captures what the system/user is currently hearing (speakers/headphones).
"""
import logging
import queue
import threading
import time
from typing import List, Optional, Tuple
import numpy as np

try:
    import soundcard as sc
except ImportError:
    sc = None

from config import AudioConfig

logger = logging.getLogger("AudioCapture")


def list_loopback_devices() -> List[Tuple[str, str]]:
    """
    Returns a list of tuples (device_id, device_name) for all available loopback devices.
    """
    if sc is None:
        logger.error("soundcard module is not installed.")
        return []

    devices = []
    try:
        mics = sc.all_microphones(include_loopback=True)
        for mic in mics:
            if getattr(mic, 'isloopback', False):
                devices.append((mic.id, mic.name))
    except Exception as e:
        logger.error(f"Error listing loopback audio devices: {e}")
    return devices


def get_loopback_microphone(target_name: Optional[str] = None):
    """
    Finds and returns the loopback microphone for the default speaker or the specified device name.
    """
    if sc is None:
        raise RuntimeError("soundcard is not installed. Run 'pip install soundcard'.")

    try:
        loopback_mics = [m for m in sc.all_microphones(include_loopback=True) if getattr(m, 'isloopback', False)]
    except Exception as e:
        logger.error(f"Error querying audio microphones: {e}")
        loopback_mics = []

    if not loopback_mics:
        logger.warning("No WASAPI loopback microphones found. Falling back to default microphone.")
        return sc.default_microphone()

    if target_name:
        for mic in loopback_mics:
            if target_name.lower() in mic.name.lower():
                logger.info(f"Selected matched loopback microphone: {mic.name}")
                return mic

    # Try to match the default speaker's name
    try:
        default_speaker = sc.default_speaker()
        for mic in loopback_mics:
            if default_speaker.name in mic.name or mic.name in default_speaker.name:
                logger.info(f"Selected loopback for default speaker: {mic.name}")
                return mic
    except Exception as e:
        logger.warning(f"Could not retrieve default speaker name: {e}")

    # Fallback to the first loopback microphone
    logger.info(f"Selected first available loopback device: {loopback_mics[0].name}")
    return loopback_mics[0]


class AudioLoopbackCapture:
    """
    Continuously records audio from Windows system output (loopback)
    and pushes 16kHz mono float32 chunks into a thread-safe Queue.
    """
    def __init__(self, config: AudioConfig, audio_queue: queue.Queue):
        self.config = config
        self.audio_queue = audio_queue
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self.device = None

    def start(self):
        """Starts the audio capture thread."""
        if self._running:
            return
        self.device = get_loopback_microphone(self.config.device_name)
        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True, name="AudioCaptureThread")
        self._thread.start()
        logger.info(f"Audio capture started on device: {getattr(self.device, 'name', 'Unknown')}")

    def stop(self):
        """Stops the audio capture thread."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        logger.info("Audio capture stopped.")

    def _capture_loop(self):
        """Internal audio recording loop using soundcard recorder context."""
        sample_rate = self.config.sample_rate
        chunk_size = self.config.chunk_size
        channels = self.config.channels

        try:
            # Open the recorder stream at 16kHz Mono
            with self.device.recorder(samplerate=sample_rate, channels=channels, blocksize=chunk_size) as recorder:
                while self._running:
                    # record returns a numpy array with shape (chunk_size, channels)
                    data = recorder.record(numframes=chunk_size)
                    
                    if data is None or len(data) == 0:
                        time.sleep(0.01)
                        continue

                    # Convert / flatten to 1D float32 array
                    if data.ndim > 1:
                        # Average channels if multi-channel, or select first channel
                        audio_frame = data.mean(axis=1).astype(np.float32)
                    else:
                        audio_frame = data.astype(np.float32)

                    # Ensure shape is exactly 1D array of length chunk_size
                    audio_frame = np.ascontiguousarray(audio_frame)

                    try:
                        self.audio_queue.put_nowait(audio_frame)
                    except queue.Full:
                        # Drop frame if queue is congested
                        try:
                            _ = self.audio_queue.get_nowait()
                            self.audio_queue.put_nowait(audio_frame)
                        except Exception:
                            pass

        except Exception as e:
            if self._running:
                logger.error(f"Fatal error in audio capture loop: {e}", exc_info=True)
                # Attempt to restart after brief pause if still running
                time.sleep(1.0)
                if self._running:
                    self._capture_loop()
