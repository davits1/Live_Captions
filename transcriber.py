"""
Transcriber Module using faster-whisper (CTranslate2).
Optimized for real-time inference on NVIDIA GPU (RTX 3060) with float16.
Passes detected language code for automated dual-pane routing.
"""
import logging
import queue
import threading
import time
from typing import Callable, Optional
import numpy as np

try:
    from faster_whisper import WhisperModel
except ImportError:
    WhisperModel = None

from config import WhisperConfig

logger = logging.getLogger("Transcriber")


class WhisperTranscriber:
    """
    Consumes sliced speech audio segments from speech_queue and transcribes them
    using faster-whisper with GPU acceleration and medical prompt tuning.
    """
    def __init__(self, config: WhisperConfig, speech_queue: queue.Queue,
                 on_transcription: Callable[[str, float, float, str], None],
                 on_status_change: Optional[Callable[[str], None]] = None):
        self.config = config
        self.speech_queue = speech_queue
        self.on_transcription = on_transcription
        self.on_status_change = on_status_change or (lambda status: None)

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self.model: Optional[WhisperModel] = None

    def initialize_model(self):
        """Initializes WhisperModel on CUDA with float16."""
        if WhisperModel is None:
            raise RuntimeError("faster-whisper is not installed. Run 'pip install faster-whisper'.")

        self.on_status_change("loading_model")
        logger.info(f"Loading faster-whisper model '{self.config.model_size}' on {self.config.device} ({self.config.compute_type})...")
        
        try:
            self.model = WhisperModel(
                self.config.model_size,
                device=self.config.device,
                compute_type=self.config.compute_type
            )
            logger.info("faster-whisper model loaded successfully on GPU.")
        except Exception as e:
            logger.warning(f"Failed to load on {self.config.device} with {self.config.compute_type}: {e}")
            if self.config.device == "cuda":
                logger.info("Attempting fallback with compute_type='int8_float16' on CUDA...")
                try:
                    self.model = WhisperModel(
                        self.config.model_size,
                        device="cuda",
                        compute_type="int8_float16"
                    )
                    logger.info("faster-whisper loaded on CUDA (int8_float16).")
                except Exception as e2:
                    logger.warning(f"CUDA fallback failed: {e2}. Falling back to CPU...")
                    self.model = WhisperModel(
                        self.config.model_size,
                        device="cpu",
                        compute_type="int8"
                    )
                    logger.info("faster-whisper loaded on CPU.")
            else:
                raise

        self.on_status_change("ready")

    def start(self):
        """Starts the transcription worker thread."""
        if self._running:
            return
        if self.model is None:
            self.initialize_model()

        self._running = True
        self._thread = threading.Thread(target=self._transcribe_loop, daemon=True, name="WhisperTranscriberThread")
        self._thread.start()
        logger.info("Whisper transcriber thread started.")

    def stop(self):
        """Stops the transcription worker thread."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3.0)
        logger.info("Whisper transcriber stopped.")

    def _transcribe_loop(self):
        """Consumes speech segments and performs inference."""
        self.on_status_change("listening")

        while self._running:
            try:
                # Wait for next speech audio segment
                audio_segment = self.speech_queue.get(timeout=0.3)
            except queue.Empty:
                continue

            if audio_segment is None or len(audio_segment) == 0:
                continue

            duration_s = len(audio_segment) / 16000.0
            logger.debug(f"Transcribing audio segment ({duration_s:.2f}s)...")
            self.on_status_change("transcribing")

            t_start = time.perf_counter()

            try:
                task = getattr(self.config, "task", "transcribe") or "transcribe"
                if task not in ("transcribe", "translate"):
                    task = "transcribe"
                use_prompt = getattr(self.config, "use_initial_prompt", True)
                effective_prompt = (
                    self.config.initial_prompt
                    if (use_prompt and self.config.initial_prompt)
                    else None
                )

                # Transcribe with faster-whisper
                segments, info = self.model.transcribe(
                    audio_segment,
                    language=self.config.language,
                    task=task,
                    beam_size=self.config.beam_size,
                    initial_prompt=effective_prompt,
                    condition_on_previous_text=self.config.condition_on_previous_text,
                    vad_filter=False, # Handled externally by Silero VAD
                    temperature=0.0
                )

                transcribed_texts = []
                for seg in segments:
                    text = seg.text.strip()
                    if text:
                        transcribed_texts.append(text)

                t_elapsed = time.perf_counter() - t_start
                detected_lang = (
                    info.language.lower()
                    if (info and info.language)
                    else (self.config.language or "en")
                )

                if transcribed_texts:
                    full_text = " ".join(transcribed_texts)
                    logger.info(f"[{detected_lang.upper()} {t_elapsed*1000:.0f}ms] {full_text}")
                    self.on_transcription(full_text, duration_s, t_elapsed, detected_lang)

            except Exception as e:
                logger.error(f"Error during transcription: {e}", exc_info=True)

            finally:
                if self._running:
                    self.on_status_change("listening")
