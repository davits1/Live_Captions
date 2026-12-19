"""
Configuration module for Real-Time Medical Live Captions.
Allows tuning Whisper, Silero VAD, Audio Capture, Dual-Pane Split View, and PyQt6 Floating Overlay.
Supports saving and loading persistent preferences from settings.json.
"""
import json
import os
import logging
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any

logger = logging.getLogger("Config")
SETTINGS_FILE = "settings.json"

MODE_INTERPRETATION = "interpretation"
MODE_VIDEOS = "videos"

MODE_ORDER = (MODE_INTERPRETATION, MODE_VIDEOS)

NOTES_MODE_DOCK_LEFT = "dock_left"
NOTES_MODE_DOCK_RIGHT = "dock_right"
NOTES_MODE_FLOATING = "floating"


def normalize_notes_mode(mode: Optional[str]) -> str:
    """Normalizes notes placement mode to one of the canonical values."""
    if not mode:
        return NOTES_MODE_DOCK_LEFT
    cleaned = str(mode).strip().lower()
    if cleaned in (NOTES_MODE_DOCK_LEFT, "left", "izquierda"):
        return NOTES_MODE_DOCK_LEFT
    if cleaned in (NOTES_MODE_DOCK_RIGHT, "right", "derecha"):
        return NOTES_MODE_DOCK_RIGHT
    if cleaned in (NOTES_MODE_FLOATING, "float", "flotante"):
        return NOTES_MODE_FLOATING
    return NOTES_MODE_DOCK_LEFT

MODE_META: Dict[str, Dict[str, str]] = {
    MODE_INTERPRETATION: {
        "id": MODE_INTERPRETATION,
        "name": "Interpretación",
        "icon": "🩺",
        "subtitle": "Trabajo médico / bilingüe",
        "description": "Configuración de trabajo independiente (columnas, idiomas, posición y vocabulario médico).",
    },
    MODE_VIDEOS: {
        "id": MODE_VIDEOS,
        "name": "Videos",
        "icon": "🎬",
        "subtitle": "YouTube, Twitch y otros idiomas",
        "description": "Configuración independiente para subtitular videos sin alterar tu perfil de trabajo.",
    },
}


def normalize_mode_id(mode: Optional[str]) -> Optional[str]:
    """Normalizes user/CLI mode aliases into a canonical mode ID."""
    if not mode:
        return None
    cleaned = str(mode).strip().lower()
    if cleaned in ("interpretation", "interpretacion", "interpretación", "work", "trabajo", "1"):
        return MODE_INTERPRETATION
    if cleaned in ("videos", "video", "media", "subtitulos", "subtítulos", "2"):
        return MODE_VIDEOS
    return None


def get_mode_meta(mode_id: Optional[str]) -> Dict[str, str]:
    """Returns metadata dict for a mode ID, defaulting to Interpretación."""
    canonical = normalize_mode_id(mode_id) or MODE_INTERPRETATION
    return MODE_META[canonical]


@dataclass
class AudioConfig:
    """Settings for audio loopback capture."""
    sample_rate: int = 16000           # 16 kHz is required by Silero VAD and Whisper
    channels: int = 1                  # Mono
    chunk_size: int = 512              # 512 samples = 32ms at 16kHz (Standard Silero VAD frame)
    device_name: Optional[str] = None  # None selects Windows default playback device loopback


@dataclass
class VADConfig:
    """Settings for Silero Voice Activity Detection."""
    threshold: float = 0.5             # Speech probability threshold (0.0 to 1.0)
    min_speech_duration_ms: int = 250  # Filter out brief clicks/noises under 250ms
    min_silence_duration_ms: int = 500 # Duration of silence in ms to consider speech ended and trigger transcription
    max_speech_duration_s: float = 12.0 # Maximum seconds before forcing a transcription cut
    speech_pad_ms: int = 64            # Padding at beginning/end of speech chunks to avoid clipping words


@dataclass
class WhisperConfig:
    """Settings for faster-whisper real-time transcription."""
    model_size: str = "large-v3-turbo" # large-v3-turbo fits easily in 12GB RTX 3060 VRAM
    device: str = "cuda"               # 'cuda' for GPU or 'cpu'
    compute_type: str = "float16"      # 'float16' for RTX 3060; fallback 'int8_float16' or 'int8'
    language: Optional[str] = None     # None = Detección automática bilingüe (Inglés y Español)
    beam_size: int = 1                 # Beam size 1 provides lowest latency for real-time captions
    condition_on_previous_text: bool = False # False avoids repetitive loop hallucinations
    task: str = "transcribe"           # 'transcribe' (idioma original) o 'translate' (traducir directo a Inglés)
    use_initial_prompt: bool = True    # True activa el vocabulario especializado; False lo omite sin borrarlo
    
    # Prompt bilingüe médico para asistir a Whisper con terminología en inglés y español
    initial_prompt: str = (
        "Medical interpretation session between English-speaking doctor and Spanish-speaking patient. "
        "Clinical vocabulary: anamnesis, symptoms, diagnosis, prescription, dosage, milligrams, mg, "
        "hypertension, diabetes mellitus, headache, shortness of breath, chest pain, blood pressure, "
        "síntomas, diagnóstico, prescripción, posología, hipertensión, cefalea, disnea, dolor torácico, presión arterial."
    )


@dataclass
class UIConfig:
    """Settings for the PyQt6 floating overlay window."""
    window_title: str = "Medical Live Captions (Dual-Pane Loopback)"
    default_width: int = 1080          # Ancho amplio para acomodar cómodamente 2 columnas
    default_height: int = 280
    window_x: Optional[int] = None     # Última posición X guardada en pantalla (None = posición por defecto del SO)
    window_y: Optional[int] = None     # Última posición Y guardada en pantalla
    min_width: int = 500
    min_height: int = 140
    
    # View mode: 'split' (2 columnas configurables) o 'single' (columna única)
    view_mode: str = "split"
    dual_left_lang: str = "en"         # Idioma columna izquierda en modo 2 columnas
    dual_right_lang: str = "es"        # Idioma columna derecha en modo 2 columnas
    translation_target_lang: str = "es" # Idioma destino de traducción Argos en modo Columna Única
    
    # Typography & Appearance
    theme: str = "cyberpunk"           # 'cyberpunk', 'win98', 'matrix', 'midnight', 'dracula', 'light'
    font_family: str = "Segoe UI"
    default_font_size: int = 18        # Tamaño legible para dos columnas
    min_font_size: int = 11
    max_font_size: int = 42
    translation_font_size: int = 16    # Tamaño independiente para texto traducido (desacoplado de subtítulos)
    line_spacing: float = 1.30         # Multiplicador de interlineado (Line-height)
    
    # Colors
    en_text_color: str = "#00E5FF"     # Cyan Eléctrico para Doctor / Inglés
    es_text_color: str = "#FFE600"     # Amarillo Neón para Paciente / Español
    text_color: str = "#FFE600"        # Color general de fallback
    secondary_text_color: str = "#A0A0A0"
    background_color: str = "rgba(14, 16, 22, 0.85)" # Fondo translúcido oscuro
    border_color: str = "rgba(255, 230, 0, 0.25)"
    
    # Opacity & Solid Mode
    opaque_mode: bool = False          # Modo 100% opaco con fondo negro sólido sin transparencia
    window_opacity: float = 0.84       # Opacidad general de la ventana en modo translúcido
    min_opacity: float = 0.20
    max_opacity: float = 1.00
    
    # Text History Buffer
    max_lines_history: int = 100       # Keep last N lines in memory
    
    # Contextual Translation Panel (Offline / HIPAA-compliant)
    translation_enabled: bool = False  # Toggle for the lower translation panel (Off by default)

    # Companion Minimalist Notes Panel (RAM-only / HIPAA-compliant — text is NEVER persisted)
    notes_enabled: bool = True
    notes_mode: str = NOTES_MODE_DOCK_LEFT  # 'dock_left', 'dock_right', or 'floating'
    notes_width: int = 360
    notes_float_width: int = 380
    notes_float_height: int = 280
    notes_float_x: Optional[int] = None
    notes_float_y: Optional[int] = None
    notes_font_size: int = 13


@dataclass
class ModeProfile:
    """Per-mode isolated configuration (window geometry, languages, columns, prompt toggle, theme & typography)."""
    # Window geometry
    default_width: int = 1080
    default_height: int = 280
    window_x: Optional[int] = None
    window_y: Optional[int] = None

    # Columns & languages
    view_mode: str = "split"
    dual_left_lang: str = "en"
    dual_right_lang: str = "es"
    translation_target_lang: str = "es"
    whisper_language: Optional[str] = None
    whisper_task: str = "transcribe"
    use_initial_prompt: bool = True

    # Appearance & typography
    theme: str = "cyberpunk"
    font_family: str = "Segoe UI"
    default_font_size: int = 18
    translation_font_size: int = 16
    line_spacing: float = 1.30
    en_text_color: str = "#00E5FF"
    es_text_color: str = "#FFE600"
    text_color: str = "#FFE600"
    secondary_text_color: str = "#A0A0A0"
    background_color: str = "rgba(14, 16, 22, 0.85)"
    border_color: str = "rgba(255, 230, 0, 0.25)"
    opaque_mode: bool = False
    window_opacity: float = 0.84

    # Companion Minimalist Notes Panel (RAM-only — note text is NEVER stored)
    notes_enabled: bool = True
    notes_mode: str = NOTES_MODE_DOCK_LEFT
    notes_width: int = 360
    notes_float_width: int = 380
    notes_float_height: int = 280
    notes_float_x: Optional[int] = None
    notes_float_y: Optional[int] = None
    notes_font_size: int = 13

    @classmethod
    def default_interpretation(cls) -> "ModeProfile":
        """Default profile tailored for bilingual medical interpretation."""
        return cls(
            default_width=1080,
            default_height=280,
            window_x=None,
            window_y=None,
            view_mode="split",
            dual_left_lang="en",
            dual_right_lang="es",
            translation_target_lang="es",
            whisper_language=None,
            whisper_task="transcribe",
            use_initial_prompt=True,
            theme="cyberpunk",
            font_family="Segoe UI",
            default_font_size=18,
            translation_font_size=16,
            line_spacing=1.30,
            en_text_color="#00E5FF",
            es_text_color="#FFE600",
            text_color="#FFE600",
            secondary_text_color="#A0A0A0",
            background_color="rgba(16, 18, 22, 0.85)",
            border_color="rgba(255, 230, 0, 0.35)",
            opaque_mode=False,
            window_opacity=0.84,
            notes_enabled=True,
            notes_mode=NOTES_MODE_DOCK_LEFT,
            notes_width=360,
            notes_float_width=380,
            notes_float_height=280,
            notes_float_x=None,
            notes_float_y=None,
            notes_font_size=13,
        )

    @classmethod
    def default_videos(cls) -> "ModeProfile":
        """Default profile tailored for subtitling YouTube/Twitch videos in other languages."""
        return cls(
            default_width=920,
            default_height=200,
            window_x=None,
            window_y=None,
            view_mode="single",
            dual_left_lang="ja",
            dual_right_lang="es",
            translation_target_lang="es",
            whisper_language=None,
            whisper_task="transcribe",
            use_initial_prompt=False,
            theme="cyberpunk",
            font_family="Segoe UI",
            default_font_size=20,
            translation_font_size=18,
            line_spacing=1.30,
            en_text_color="#00E5FF",
            es_text_color="#FFE600",
            text_color="#FFE600",
            secondary_text_color="#A0A0A0",
            background_color="rgba(16, 18, 22, 0.85)",
            border_color="rgba(255, 230, 0, 0.35)",
            opaque_mode=False,
            window_opacity=0.88,
            notes_enabled=False,
            notes_mode=NOTES_MODE_DOCK_LEFT,
            notes_width=360,
            notes_float_width=380,
            notes_float_height=280,
            notes_float_x=None,
            notes_float_y=None,
            notes_font_size=13,
        )

    @classmethod
    def default_for_mode(cls, mode_id: str) -> "ModeProfile":
        if normalize_mode_id(mode_id) == MODE_VIDEOS:
            return cls.default_videos()
        return cls.default_interpretation()

    @classmethod
    def from_live(cls, ui: UIConfig, whisper: WhisperConfig) -> "ModeProfile":
        """Captures all per-mode fields from the live UIConfig and WhisperConfig."""
        return cls(
            default_width=ui.default_width,
            default_height=ui.default_height,
            window_x=ui.window_x,
            window_y=ui.window_y,
            view_mode=ui.view_mode,
            dual_left_lang=ui.dual_left_lang,
            dual_right_lang=ui.dual_right_lang,
            translation_target_lang=ui.translation_target_lang,
            whisper_language=whisper.language,
            whisper_task=whisper.task,
            use_initial_prompt=whisper.use_initial_prompt,
            theme=ui.theme,
            font_family=ui.font_family,
            default_font_size=ui.default_font_size,
            translation_font_size=ui.translation_font_size,
            line_spacing=ui.line_spacing,
            en_text_color=ui.en_text_color,
            es_text_color=ui.es_text_color,
            text_color=ui.text_color,
            secondary_text_color=ui.secondary_text_color,
            background_color=ui.background_color,
            border_color=ui.border_color,
            opaque_mode=ui.opaque_mode,
            window_opacity=ui.window_opacity,
            notes_enabled=bool(getattr(ui, "notes_enabled", True)),
            notes_mode=normalize_notes_mode(getattr(ui, "notes_mode", NOTES_MODE_DOCK_LEFT)),
            notes_width=int(getattr(ui, "notes_width", 360)),
            notes_float_width=int(getattr(ui, "notes_float_width", 380)),
            notes_float_height=int(getattr(ui, "notes_float_height", 280)),
            notes_float_x=getattr(ui, "notes_float_x", None),
            notes_float_y=getattr(ui, "notes_float_y", None),
            notes_font_size=int(getattr(ui, "notes_font_size", 13)),
        )

    def apply_to_live(self, ui: UIConfig, whisper: WhisperConfig):
        """Applies this profile's isolated fields onto the live UIConfig and WhisperConfig."""
        ui.default_width = self.default_width
        ui.default_height = self.default_height
        ui.window_x = self.window_x
        ui.window_y = self.window_y
        ui.view_mode = self.view_mode
        ui.dual_left_lang = self.dual_left_lang
        ui.dual_right_lang = self.dual_right_lang
        ui.translation_target_lang = self.translation_target_lang
        whisper.language = self.whisper_language
        whisper.task = self.whisper_task
        whisper.use_initial_prompt = self.use_initial_prompt
        ui.theme = self.theme
        ui.font_family = self.font_family
        ui.default_font_size = self.default_font_size
        ui.translation_font_size = self.translation_font_size
        ui.line_spacing = self.line_spacing
        ui.en_text_color = self.en_text_color
        ui.es_text_color = self.es_text_color
        ui.text_color = self.text_color
        ui.secondary_text_color = self.secondary_text_color
        ui.background_color = self.background_color
        ui.border_color = self.border_color
        ui.opaque_mode = self.opaque_mode
        ui.window_opacity = self.window_opacity
        ui.notes_enabled = bool(self.notes_enabled)
        ui.notes_mode = normalize_notes_mode(self.notes_mode)
        ui.notes_width = int(self.notes_width)
        ui.notes_float_width = int(self.notes_float_width)
        ui.notes_float_height = int(self.notes_float_height)
        ui.notes_float_x = self.notes_float_x
        ui.notes_float_y = self.notes_float_y
        ui.notes_font_size = int(self.notes_font_size)


def _default_profiles() -> Dict[str, ModeProfile]:
    return {
        MODE_INTERPRETATION: ModeProfile.default_interpretation(),
        MODE_VIDEOS: ModeProfile.default_videos(),
    }


@dataclass
class AppConfig:
    audio: AudioConfig = field(default_factory=AudioConfig)
    vad: VADConfig = field(default_factory=VADConfig)
    whisper: WhisperConfig = field(default_factory=WhisperConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    active_mode: str = MODE_INTERPRETATION
    profiles: Dict[str, ModeProfile] = field(default_factory=_default_profiles)

    def ensure_profiles(self):
        """Guarantees both built-in mode profiles exist and active_mode is valid."""
        if not isinstance(self.profiles, dict):
            self.profiles = _default_profiles()
        for mode_id in MODE_ORDER:
            if mode_id not in self.profiles or not isinstance(self.profiles[mode_id], ModeProfile):
                self.profiles[mode_id] = ModeProfile.default_for_mode(mode_id)
        self.active_mode = normalize_mode_id(self.active_mode) or MODE_INTERPRETATION

    def get_profile(self, mode_id: Optional[str] = None) -> ModeProfile:
        """Returns the ModeProfile for the given mode (or active mode if omitted)."""
        self.ensure_profiles()
        canonical = normalize_mode_id(mode_id) or self.active_mode
        return self.profiles[canonical]

    def sync_active_profile_from_live(self):
        """Snapshots live ui/whisper fields into the active mode's profile."""
        self.ensure_profiles()
        self.profiles[self.active_mode] = ModeProfile.from_live(self.ui, self.whisper)

    def apply_profile_to_live(self, mode_id: str):
        """Activates mode_id and applies its profile to live ui/whisper fields."""
        self.ensure_profiles()
        canonical = normalize_mode_id(mode_id) or MODE_INTERPRETATION
        self.active_mode = canonical
        self.profiles[canonical].apply_to_live(self.ui, self.whisper)

    def switch_mode(self, new_mode: str, save_current: bool = True) -> str:
        """Saves current live settings into the current mode and activates new_mode."""
        self.ensure_profiles()
        canonical = normalize_mode_id(new_mode) or MODE_INTERPRETATION
        if save_current:
            self.sync_active_profile_from_live()
        self.apply_profile_to_live(canonical)
        return canonical

    def reset_active_mode_defaults(self):
        """Resets only the active mode's profile to defaults without touching other modes."""
        self.ensure_profiles()
        self.profiles[self.active_mode] = ModeProfile.default_for_mode(self.active_mode)
        self.profiles[self.active_mode].apply_to_live(self.ui, self.whisper)

    def save_to_json(self, filepath: str = SETTINGS_FILE):
        """Serializes current configuration (including all mode profiles) to settings.json."""
        try:
            self.sync_active_profile_from_live()
            data = asdict(self)
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
            logger.info(f"Settings saved successfully to {filepath} (active_mode={self.active_mode})")
        except Exception as e:
            logger.error(f"Error saving settings to {filepath}: {e}")

    @classmethod
    def load_from_json(cls, filepath: str = SETTINGS_FILE) -> "AppConfig":
        """
        Loads configuration from settings.json if it exists, otherwise returns defaults.
        Automatically migrates legacy single-profile settings.json into the 'interpretation' profile.
        """
        config = cls()
        if not os.path.exists(filepath):
            config.apply_profile_to_live(config.active_mode)
            return config

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            if "audio" in data and isinstance(data["audio"], dict):
                for k, v in data["audio"].items():
                    if hasattr(config.audio, k):
                        setattr(config.audio, k, v)

            if "vad" in data and isinstance(data["vad"], dict):
                for k, v in data["vad"].items():
                    if hasattr(config.vad, k):
                        setattr(config.vad, k, v)

            if "whisper" in data and isinstance(data["whisper"], dict):
                for k, v in data["whisper"].items():
                    if hasattr(config.whisper, k):
                        setattr(config.whisper, k, v)

            if "ui" in data and isinstance(data["ui"], dict):
                for k, v in data["ui"].items():
                    if hasattr(config.ui, k):
                        setattr(config.ui, k, v)

            raw_profiles = data.get("profiles")
            if isinstance(raw_profiles, dict) and raw_profiles:
                loaded_profiles: Dict[str, ModeProfile] = {}
                for mode_id in MODE_ORDER:
                    prof = ModeProfile.default_for_mode(mode_id)
                    raw_prof = raw_profiles.get(mode_id)
                    if isinstance(raw_prof, dict):
                        for k, v in raw_prof.items():
                            if hasattr(prof, k):
                                setattr(prof, k, v)
                    loaded_profiles[mode_id] = prof
                config.profiles = loaded_profiles
                config.active_mode = normalize_mode_id(data.get("active_mode")) or MODE_INTERPRETATION
                config.apply_profile_to_live(config.active_mode)
            else:
                # Legacy settings.json migration: preserve existing setup as 'interpretation'
                config.profiles = {
                    MODE_INTERPRETATION: ModeProfile.from_live(config.ui, config.whisper),
                    MODE_VIDEOS: ModeProfile.default_videos(),
                }
                config.active_mode = MODE_INTERPRETATION
                config.apply_profile_to_live(MODE_INTERPRETATION)
                logger.info("Migrated legacy settings.json into 'interpretation' mode profile.")

            logger.info(f"Settings loaded successfully from {filepath} (active_mode={config.active_mode})")
        except Exception as e:
            logger.error(f"Error loading settings from {filepath}, using defaults: {e}")

        return config


# Global default instance loaded from settings.json
DEFAULT_CONFIG = AppConfig.load_from_json()
