"""
Silero VAD (Voice Activity Detection) Stream Processor.
Segments continuous audio stream into precise speech chunks to eliminate hallucinations on silence.
"""
import collections
import logging
import queue
import threading
import time
from typing import Optional
import numpy as np
import torch

from config import VADConfig, AudioConfig

logger = logging.getLogger("VADProcessor")


class SileroVADProcessor:
    """
    Consumes raw 16kHz audio chunks from audio_queue, evaluates speech probability with Silero VAD,
    and pushes concatenated speech segments into speech_queue for Whisper transcription.
    """
    def __init__(self, audio_config: AudioConfig, vad_config: VADConfig,
                 audio_queue: queue.Queue, speech_queue: queue.Queue):
        self.audio_config = audio_config
        self.vad_config = vad_config
        self.audio_queue = audio_queue
        self.speech_queue = speech_queue

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self.model = None

        # Pre-speech buffer to prevent clipping initial syllables (e.g., ~150-200ms)
        self.pre_buffer_size = max(4, int(self.vad_config.speech_pad_ms / 32))
        self.pre_buffer = collections.deque(maxlen=self.pre_buffer_size)

        self._load_model()

    def _load_model(self):
        """Loads the Silero VAD neural network model."""
        logger.info("Loading Silero VAD model...")
        try:
            # Attempt loading via silero_vad package
            from silero_vad import load_silero_vad
            self.model = load_silero_vad()
            logger.info("Loaded Silero VAD from silero_vad package.")
        except Exception as e:
            logger.warning(f"Could not load via silero_vad package ({e}). Trying torch.hub...")
            try:
                self.model, _ = torch.hub.load(
                    repo_or_dir='snakers4/silero-vad',
                    model='silero_vad',
                    force_reload=False,
                    trust_repo=True
                )
                logger.info("Loaded Silero VAD via torch.hub.")
            except Exception as e2:
                logger.error(f"Failed to load Silero VAD: {e2}")
                raise

        # Put model in eval mode
        if hasattr(self.model, "eval"):
            self.model.eval()

    def start(self):
        """Starts the VAD processing thread."""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._process_loop, daemon=True, name="VADProcessorThread")
        self._thread.start()
        logger.info("VAD processor started.")

    def stop(self):
        """Stops the VAD processing thread."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        logger.info("VAD processor stopped.")

    def _process_loop(self):
        """Main loop that evaluates audio chunks against Silero VAD."""
        sample_rate = self.audio_config.sample_rate
        chunk_size = self.audio_config.chunk_size
        threshold = self.vad_config.threshold
        
        # Timing constants in number of 32ms chunks
        chunk_duration_ms = (chunk_size / sample_rate) * 1000.0  # 32ms
        min_speech_chunks = max(1, int(self.vad_config.min_speech_duration_ms / chunk_duration_ms))
        min_silence_chunks = max(1, int(self.vad_config.min_silence_duration_ms / chunk_duration_ms))
        max_speech_chunks = int((self.vad_config.max_speech_duration_s * 1000.0) / chunk_duration_ms)

        is_speaking = False
        speech_chunks = []
        silence_counter = 0
        current_speech_chunks_count = 0

        # Reset model internal states if available
        if hasattr(self.model, "reset_states"):
            self.model.reset_states()

        while self._running:
            try:
                # Wait for next 512-sample audio chunk
                frame = self.audio_queue.get(timeout=0.2)
            except queue.Empty:
                continue

            if frame is None or len(frame) != chunk_size:
                continue

            # Convert numpy float32 chunk to PyTorch Tensor
            tensor_chunk = torch.from_numpy(frame).float()
            
            with torch.no_grad():
                try:
                    speech_prob = self.model(tensor_chunk, sample_rate).item()
                except Exception:
                    # Fallback in case of call signature variation
                    speech_prob = self.model(tensor_chunk).item()

            if speech_prob >= threshold:
                # Active speech frame
                if not is_speaking:
                    # Speech starting! Include pre-speech buffer to preserve initial consonants
                    is_speaking = True
                    speech_chunks = list(self.pre_buffer)
                    silence_counter = 0
                    current_speech_chunks_count = len(speech_chunks)

                speech_chunks.append(frame)
                current_speech_chunks_count += 1
                silence_counter = 0

                # Check if speech exceeded maximum chunk duration (force segment cut)
                if current_speech_chunks_count >= max_speech_chunks:
                    self._emit_segment(speech_chunks)
                    speech_chunks = []
                    is_speaking = False
                    if hasattr(self.model, "reset_states"):
                        self.model.reset_states()

            else:
                # Silence or non-speech frame
                if is_speaking:
                    speech_chunks.append(frame)
                    silence_counter += 1

                    # Check if silence duration reached threshold
                    if silence_counter >= min_silence_chunks:
                        # Only emit if total speech meets minimum speech duration
                        if (len(speech_chunks) - silence_counter) >= min_speech_chunks:
                            self._emit_segment(speech_chunks)
                        speech_chunks = []
                        is_speaking = False
                        silence_counter = 0
                        if hasattr(self.model, "reset_states"):
                            self.model.reset_states()
                else:
                    # Add to circular pre-speech buffer
                    self.pre_buffer.append(frame)

    def _emit_segment(self, chunks: list):
        """Concatenates chunks into a single audio segment and pushes to speech queue."""
        if not chunks:
            return
        audio_segment = np.concatenate(chunks, axis=0).astype(np.float32)
        try:
            self.speech_queue.put_nowait(audio_segment)
        except queue.Full:
            logger.warning("Speech queue full! Dropping oldest speech segment.")
            try:
                _ = self.speech_queue.get_nowait()
                self.speech_queue.put_nowait(audio_segment)
            except Exception:
                pass
