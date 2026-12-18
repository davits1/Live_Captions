"""
Main Application Entry Point for Real-Time Medical Live Captions (Dual-Pane).
Orchestrates Audio Capture (Loopback), Silero VAD, faster-whisper, and PyQt6 Dual-Pane Overlay.
Supports dynamic engine Start/Stop, in-app Settings configuration, and console-less execution.
"""
import argparse
import logging
import queue
import signal
import sys
import os

from PyQt6.QtWidgets import QApplication, QDialog
from PyQt6.QtCore import QTimer

from config import DEFAULT_CONFIG, AppConfig, normalize_mode_id, get_mode_meta
from audio_capture import AudioLoopbackCapture, list_loopback_devices
from vad_processor import SileroVADProcessor
from transcriber import WhisperTranscriber
from gui import LiveCaptionsOverlay
from mode_selector import ModeSelectorDialog

# Setup Root Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("Main")


class EngineManager:
    """
    Manages the lifecycle of audio capture, Silero VAD, and Whisper transcriber threads.
    Allows starting, stopping, and updating configuration at runtime.
    """
    def __init__(self, config: AppConfig, overlay: LiveCaptionsOverlay):
        self.config = config
        self.overlay = overlay
        self.audio_queue = queue.Queue(maxsize=150)
        self.speech_queue = queue.Queue(maxsize=30)

        self.audio_capture: AudioLoopbackCapture = None
        self.vad_processor: SileroVADProcessor = None
        self.transcriber: WhisperTranscriber = None
        self.is_running = False

        self._init_components()

    def _init_components(self):
        """Initializes backend workers."""
        try:
            self.vad_processor = SileroVADProcessor(
                audio_config=self.config.audio,
                vad_config=self.config.vad,
                audio_queue=self.audio_queue,
                speech_queue=self.speech_queue
            )

            self.transcriber = WhisperTranscriber(
                config=self.config.whisper,
                speech_queue=self.speech_queue,
                on_transcription=self._on_transcription,
                on_status_change=self._on_status_change
            )

            self.audio_capture = AudioLoopbackCapture(
                config=self.config.audio,
                audio_queue=self.audio_queue
            )
        except Exception as e:
            logger.error(f"Error initializing engine components: {e}", exc_info=True)
            self.overlay.status_signal.emit("error")

    def start(self):
        """Starts all pipeline threads."""
        if self.is_running:
            return
        logger.info("Starting Live Captions Engine...")
        if self.vad_processor:
            self.vad_processor.start()
        if self.transcriber:
            self.transcriber.start()
        if self.audio_capture:
            self.audio_capture.start()
        self.is_running = True
        logger.info("Engine running.")

    def stop(self):
        """Stops all pipeline threads."""
        if not self.is_running:
            return
        logger.info("Stopping Live Captions Engine...")
        if self.audio_capture:
            self.audio_capture.stop()
        if self.vad_processor:
            self.vad_processor.stop()
        if self.transcriber:
            self.transcriber.stop()
        self.is_running = False
        logger.info("Engine stopped.")

    def update_config(self, new_config: AppConfig):
        """Applies updated configuration to backend components."""
        logger.info("Applying new engine configuration...")
        old_device = self.config.audio.device_name
        self.config = new_config

        # Update whisper prompt and model settings
        if self.transcriber:
            self.transcriber.config = new_config.whisper

        # Restart audio capture if device changed
        if self.audio_capture and old_device != new_config.audio.device_name:
            logger.info("Audio device changed, restarting capture...")
            self.audio_capture.stop()
            self.audio_capture.config = new_config.audio
            if self.is_running:
                self.audio_capture.start()

    def _on_transcription(self, text: str, duration_s: float, elapsed_s: float, language: str):
        """Relays transcription and detected language code to the Dual-Pane overlay."""
        self.overlay.new_caption_signal.emit(text, duration_s, elapsed_s, language)

    def _on_status_change(self, status: str):
        self.overlay.status_signal.emit(status)


def parse_arguments() -> argparse.Namespace:
    """Parses command line arguments."""
    parser = argparse.ArgumentParser(
        description="Real-Time Medical Live Captions for Windows System Audio (Loopback)."
    )
    parser.add_argument(
        "--debug", action="store_true",
        help="Enable verbose debug logging in terminal"
    )
    parser.add_argument(
        "--list_devices", action="store_true",
        help="List all available loopback audio devices and exit"
    )
    parser.add_argument(
        "--mode", type=str, default=None,
        help="Start directly in a mode ('interpretation'/'work' or 'videos'/'media') skipping the startup selector"
    )
    return parser.parse_args()


def main():
    args = parse_arguments()

    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    if args.list_devices:
        print("\n=== Dispositivos de Audio Loopback Disponibles (Salida del Sistema) ===")
        devices = list_loopback_devices()
        if not devices:
            print("No se encontraron dispositivos de loopback.")
        for idx, (dev_id, dev_name) in enumerate(devices, start=1):
            print(f"[{idx}] {dev_name} (ID: {dev_id})")
        print("\nPuedes configurar el dispositivo en la ventana de Ajustes (⚙️)\n")
        return

    # Load persistent settings from settings.json
    config = AppConfig.load_from_json()

    # Initialize PyQt6 Application
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # Select startup mode (Interpretación vs Videos) before starting Whisper/Audio
    selected_mode = normalize_mode_id(args.mode) if args.mode else None
    if args.mode and selected_mode is None:
        logger.warning(f"Modo desconocido en --mode='{args.mode}'. Mostrando selector de modo.")

    if selected_mode is None:
        selector = ModeSelectorDialog(config)
        if selector.exec() != QDialog.DialogCode.Accepted or not selector.selected_mode:
            logger.info("Inicio cancelado desde el selector de modo.")
            return
        selected_mode = selector.selected_mode

    config.apply_profile_to_live(selected_mode)
    config.save_to_json()
    mode_meta = get_mode_meta(selected_mode)
    logger.info(f"Iniciando en modo: {mode_meta['name']} ({selected_mode})")

    # Create Floating Dual-Pane Overlay GUI
    overlay = LiveCaptionsOverlay(config)

    # Initialize Engine Controller
    engine = EngineManager(config, overlay)

    # Connect UI Engine Controls
    def handle_engine_toggle(start_engine: bool):
        if start_engine:
            engine.start()
        else:
            engine.stop()

    overlay.engine_toggle_requested_signal.connect(handle_engine_toggle)
    overlay.settings_changed_signal.connect(engine.update_config)

    # Start the Engine automatically on launch
    engine.start()

    # Show overlay without activating/stealing focus
    overlay.show()

    # Setup clean shutdown handler
    def cleanup():
        logger.info("Shutting down live captions application...")
        engine.stop()

    app.aboutToQuit.connect(cleanup)

    # Allow Python to catch SIGINT / Ctrl+C inside PyQt event loop
    signal.signal(signal.SIGINT, lambda *args: app.quit())
    sigint_timer = QTimer()
    sigint_timer.start(500)
    sigint_timer.timeout.connect(lambda: None)

    # Run Application Event Loop
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
