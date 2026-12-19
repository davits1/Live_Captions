"""
Settings Dialog for Real-Time Medical Live Captions.
Allows visual customization of Typography, View Mode (Split-View vs Single-Column Universal),
Dual-Language Colors, Loopback Devices, and Diagnostics.
"""
import logging
import threading
from typing import Optional, List, Tuple
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QColor, QPalette, QTextCursor, QTextBlockFormat
from PyQt6.QtWidgets import (
    QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QSpinBox, QDoubleSpinBox, QComboBox,
    QFontComboBox, QTabWidget, QColorDialog, QPlainTextEdit,
    QGroupBox, QFormLayout, QFrame, QMessageBox, QTextEdit,
    QRadioButton, QButtonGroup, QCheckBox, QScrollArea
)

from config import (
    AppConfig,
    DEFAULT_CONFIG,
    NOTES_MODE_DOCK_LEFT,
    NOTES_MODE_DOCK_RIGHT,
    NOTES_MODE_FLOATING,
    get_mode_meta,
    normalize_notes_mode,
)
from audio_capture import list_loopback_devices
from languages import (
    SUPPORTED_LANGUAGES,
    format_language_option,
    get_language_info,
    normalize_lang_code,
)
from themes import THEMES, get_theme
from translator import (
    download_argos_language_pack,
    get_installed_argos_languages,
    is_translation_available,
)

logger = logging.getLogger("SettingsDialog")


class InAppLogHandler(logging.Handler):
    """Logging handler that appends logs to a Qt text widget."""
    def __init__(self, widget: QPlainTextEdit):
        super().__init__()
        self.widget = widget

    def emit(self, record):
        msg = self.format(record)
        try:
            self.widget.appendPlainText(msg)
            scrollbar = self.widget.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())
        except Exception:
            pass


class SettingsDialog(QDialog):
    """
    Configuration modal allowing dynamic real-time adjustment of all parameters.
    """
    settings_saved_signal = pyqtSignal(AppConfig)
    _argos_download_progress_signal = pyqtSignal(str)
    _argos_download_finished_signal = pyqtSignal(bool, str)

    def __init__(self, config: AppConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.config.ensure_profiles()
        self._mode_meta = get_mode_meta(self.config.active_mode)
        
        self.selected_en_color = self.config.ui.en_text_color
        self.selected_es_color = self.config.ui.es_text_color
        self.selected_single_color = self.config.ui.text_color
        self.current_view_mode = self.config.ui.view_mode # "split" or "single"
        self._prev_dual_left = normalize_lang_code(getattr(self.config.ui, "dual_left_lang", "en")) or "en"
        self._prev_dual_right = normalize_lang_code(getattr(self.config.ui, "dual_right_lang", "es")) or "es"
        self._is_downloading_argos = False

        self.setWindowTitle(
            f"⚙️ Configuración — Modo: {self._mode_meta['icon']} {self._mode_meta['name']}"
        )
        self.resize(740, 620)
        self.setModal(True)
        self._setup_ui()
        self._apply_dialog_styles()
        self._argos_download_progress_signal.connect(self._on_argos_download_progress)
        self._argos_download_finished_signal.connect(self._on_argos_download_finished)
        self._load_values_to_ui()
        self._update_preview()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(12)

        mode_banner = QLabel(
            f"{self._mode_meta['icon']}  Editando modo: <b>{self._mode_meta['name']}</b> — "
            "Ventana, columnas, idiomas, prompt médico, tema, fuente y opacidad se guardan solo en este modo.",
            self,
        )
        mode_banner.setWordWrap(True)
        mode_banner.setStyleSheet(
            "background-color: rgba(112, 214, 255, 0.12); color: #D8EEFF; "
            "border: 1px solid rgba(112, 214, 255, 0.35); border-radius: 6px; "
            "padding: 6px 10px; font-size: 11.5px;"
        )
        main_layout.addWidget(mode_banner)

        self.tab_widget = QTabWidget(self)
        self.tab_widget.setObjectName("settingsTabWidget")

        # --- TAB 1: VISTA Y TEXTO ---
        self.tab_typography = QWidget()
        self._setup_typography_tab()
        self.tab_widget.addTab(self.tab_typography, "🔤 Vista y Texto")

        # --- TAB 2: APARIENCIA ---
        self.tab_appearance = QWidget()
        self._setup_appearance_tab()
        self.tab_widget.addTab(self.tab_appearance, "🎨 Apariencia")

        # --- TAB 3: AUDIO Y MOTOR ---
        self.tab_audio = QWidget()
        self._setup_audio_tab()
        self.tab_widget.addTab(self.tab_audio, "🎧 Audio y Motor")

        # --- TAB 4: REGISTROS ---
        self.tab_logs = QWidget()
        self._setup_logs_tab()
        self.tab_widget.addTab(self.tab_logs, "📋 Registros")

        main_layout.addWidget(self.tab_widget)

        # Bottom Action Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        self.btn_restore = QPushButton("↩️ Restaurar Predeterminados")
        self.btn_restore.clicked.connect(self._restore_defaults)
        btn_layout.addWidget(self.btn_restore)

        btn_layout.addStretch(1)

        self.btn_cancel = QPushButton("Cancelar")
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_cancel)

        self.btn_save = QPushButton("💾 Guardar y Aplicar")
        self.btn_save.setObjectName("btnSave")
        self.btn_save.clicked.connect(self._save_and_apply)
        btn_layout.addWidget(self.btn_save)

        main_layout.addLayout(btn_layout)

    def _setup_typography_tab(self):
        layout = QVBoxLayout(self.tab_typography)
        layout.setSpacing(10)

        # View Mode Selection Group
        mode_group = QGroupBox("Modo de Visualización de la Ventana")
        mode_group_layout = QVBoxLayout(mode_group)
        mode_group_layout.setSpacing(8)

        mode_layout = QHBoxLayout()
        mode_layout.setSpacing(20)

        self.radio_split = QRadioButton("🌐 Dividido en 2 Columnas (Bilingüe Configurable)")
        self.radio_single = QRadioButton("📺 Columna Única Universal (Videos, Charlas, Monolingüe)")

        self.mode_button_group = QButtonGroup(self)
        self.mode_button_group.addButton(self.radio_split, 1)
        self.mode_button_group.addButton(self.radio_single, 2)
        self.mode_button_group.buttonToggled.connect(self._on_mode_toggled)

        mode_layout.addWidget(self.radio_split)
        mode_layout.addWidget(self.radio_single)
        mode_group_layout.addLayout(mode_layout)

        # Configurable language pair row for Dual-Pane mode
        self.dual_langs_row_widget = QWidget(self)
        dual_langs_layout = QHBoxLayout(self.dual_langs_row_widget)
        dual_langs_layout.setContentsMargins(0, 2, 0, 0)
        dual_langs_layout.setSpacing(10)

        dual_langs_layout.addWidget(QLabel("Columna Izquierda:"))
        self.dual_left_combo = QComboBox(self)
        for code, _, _, _ in SUPPORTED_LANGUAGES:
            self.dual_left_combo.addItem(format_language_option(code), code)
        self.dual_left_combo.currentIndexChanged.connect(lambda: self._on_dual_langs_changed("left"))
        dual_langs_layout.addWidget(self.dual_left_combo, 1)

        dual_langs_layout.addWidget(QLabel("Columna Derecha:"))
        self.dual_right_combo = QComboBox(self)
        for code, _, _, _ in SUPPORTED_LANGUAGES:
            self.dual_right_combo.addItem(format_language_option(code), code)
        self.dual_right_combo.currentIndexChanged.connect(lambda: self._on_dual_langs_changed("right"))
        dual_langs_layout.addWidget(self.dual_right_combo, 1)

        mode_group_layout.addWidget(self.dual_langs_row_widget)
        layout.addWidget(mode_group)

        # Typography Options Group
        form_group = QGroupBox("Formato de Texto e Interlineado")
        form_layout = QFormLayout(form_group)
        form_layout.setSpacing(8)

        # Font Family
        self.font_combo = QFontComboBox(self)
        self.font_combo.currentFontChanged.connect(self._on_font_changed)
        form_layout.addRow("Fuente tipográfica:", self.font_combo)

        # Font Size (Subtítulos originales)
        size_layout = QHBoxLayout()
        self.size_spin = QSpinBox(self)
        self.size_spin.setRange(11, 42)
        self.size_spin.setValue(self.config.ui.default_font_size)
        self.size_spin.valueChanged.connect(self._on_size_changed)

        self.size_slider = QSlider(Qt.Orientation.Horizontal, self)
        self.size_slider.setRange(11, 42)
        self.size_slider.setValue(self.config.ui.default_font_size)
        self.size_slider.valueChanged.connect(self.size_spin.setValue)
        self.size_spin.valueChanged.connect(self.size_slider.setValue)

        size_layout.addWidget(self.size_spin)
        size_layout.addWidget(self.size_slider)
        form_layout.addRow("Tamaño subtítulos originales (pt):", size_layout)

        # Translation Font Size (Texto traducido)
        trans_size_layout = QHBoxLayout()
        self.trans_size_spin = QSpinBox(self)
        self.trans_size_spin.setRange(11, 42)
        self.trans_size_spin.setValue(getattr(self.config.ui, "translation_font_size", 16))
        self.trans_size_spin.valueChanged.connect(self._on_trans_size_changed)

        self.trans_size_slider = QSlider(Qt.Orientation.Horizontal, self)
        self.trans_size_slider.setRange(11, 42)
        self.trans_size_slider.setValue(getattr(self.config.ui, "translation_font_size", 16))
        self.trans_size_slider.valueChanged.connect(self.trans_size_spin.setValue)
        self.trans_size_spin.valueChanged.connect(self.trans_size_slider.setValue)

        trans_size_layout.addWidget(self.trans_size_spin)
        trans_size_layout.addWidget(self.trans_size_slider)
        form_layout.addRow("Tamaño texto traducido (pt):", trans_size_layout)

        # Line Spacing
        spacing_layout = QHBoxLayout()
        self.spacing_spin = QDoubleSpinBox(self)
        self.spacing_spin.setRange(1.0, 2.5)
        self.spacing_spin.setSingleStep(0.05)
        self.spacing_spin.setDecimals(2)
        self.spacing_spin.setValue(self.config.ui.line_spacing)
        self.spacing_spin.valueChanged.connect(self._on_spacing_changed)

        self.spacing_slider = QSlider(Qt.Orientation.Horizontal, self)
        self.spacing_slider.setRange(100, 250)
        self.spacing_slider.setValue(int(self.config.ui.line_spacing * 100))
        self.spacing_slider.valueChanged.connect(lambda v: self.spacing_spin.setValue(v / 100.0))
        self.spacing_spin.valueChanged.connect(lambda v: self.spacing_slider.setValue(int(v * 100)))

        spacing_layout.addWidget(self.spacing_spin)
        spacing_layout.addWidget(self.spacing_slider)
        form_layout.addRow("Interlineado (Line-height):", spacing_layout)

        layout.addWidget(form_group)

        # Color Selection Group
        self.color_group = QGroupBox("Colores del Texto")
        self.color_layout = QFormLayout(self.color_group)
        self.color_layout.setSpacing(8)

        # English (Doctor) Color Picker
        self.en_color_row = QHBoxLayout()
        self.en_color_btn = QPushButton("🎨 Seleccionar Color")
        self.en_color_btn.clicked.connect(self._pick_en_color)
        self.en_color_sample = QLabel("  🇺🇸 English (Doctor)  ")
        self.en_color_sample.setStyleSheet(f"background-color: #0A0C10; color: {self.selected_en_color}; font-weight: bold; padding: 4px; border-radius: 4px;")
        self.en_color_row.addWidget(self.en_color_btn)
        self.en_color_row.addWidget(self.en_color_sample)
        self.en_color_row.addStretch(1)
        self.color_layout.addRow("Color 🇺🇸 Inglés (Doctor):", self.en_color_row)

        # Spanish (Patient) Color Picker
        self.es_color_row = QHBoxLayout()
        self.es_color_btn = QPushButton("🎨 Seleccionar Color")
        self.es_color_btn.clicked.connect(self._pick_es_color)
        self.es_color_sample = QLabel("  🇪🇸 Español (Paciente)  ")
        self.es_color_sample.setStyleSheet(f"background-color: #0A0C10; color: {self.selected_es_color}; font-weight: bold; padding: 4px; border-radius: 4px;")
        self.es_color_row.addWidget(self.es_color_btn)
        self.es_color_row.addWidget(self.es_color_sample)
        self.es_color_row.addStretch(1)
        self.color_layout.addRow("Color 🇪🇸 Español (Paciente):", self.es_color_row)

        # Single-Mode Color Picker
        self.single_color_row = QHBoxLayout()
        self.single_color_btn = QPushButton("🎨 Seleccionar Color")
        self.single_color_btn.clicked.connect(self._pick_single_color)
        self.single_color_sample = QLabel("  📺 Texto Universal  ")
        self.single_color_sample.setStyleSheet(f"background-color: #0A0C10; color: {self.selected_single_color}; font-weight: bold; padding: 4px; border-radius: 4px;")
        self.single_color_row.addWidget(self.single_color_btn)
        self.single_color_row.addWidget(self.single_color_sample)
        self.single_color_row.addStretch(1)
        self.color_layout.addRow("Color Modo Universal:", self.single_color_row)

        layout.addWidget(self.color_group)

        # Live Preview Box
        self.preview_group = QGroupBox("Vista Previa en Tiempo Real")
        self.preview_layout = QHBoxLayout(self.preview_group)

        self.preview_en = QTextEdit(self)
        self.preview_en.setReadOnly(True)
        self.preview_en.setFixedHeight(90)
        self.preview_en.setPlainText("🇺🇸 DOCTOR:\nAre you experiencing any shortness of breath?")

        self.preview_es = QTextEdit(self)
        self.preview_es.setReadOnly(True)
        self.preview_es.setFixedHeight(90)
        self.preview_es.setPlainText("🇪🇸 PACIENTE:\nSí, me falta el aire cuando subo escaleras.")

        self.preview_single = QTextEdit(self)
        self.preview_single.setReadOnly(True)
        self.preview_single.setFixedHeight(90)
        self.preview_single.setPlainText("Subtítulos en tiempo real para cualquier video, charla, podcast o reunión...")

        self.preview_layout.addWidget(self.preview_en)
        self.preview_layout.addWidget(self.preview_es)
        self.preview_layout.addWidget(self.preview_single)

        layout.addWidget(self.preview_group)

    def _setup_appearance_tab(self):
        layout = QVBoxLayout(self.tab_appearance)
        layout.setSpacing(12)

        # Theme Selection Group
        theme_group = QGroupBox("Tema Visual y Estética")
        theme_layout = QVBoxLayout(theme_group)
        theme_layout.setSpacing(6)

        theme_row = QHBoxLayout()
        theme_label = QLabel("Tema Visual:")
        theme_label.setStyleSheet("font-weight: bold; color: #FFFFFF;")
        self.theme_combo = QComboBox(self)
        for key, th in THEMES.items():
            self.theme_combo.addItem(f"{th['icon']} {th['name']}", key)
        self.theme_combo.currentIndexChanged.connect(self._on_theme_combo_changed)

        theme_row.addWidget(theme_label)
        theme_row.addWidget(self.theme_combo, 1)
        theme_layout.addLayout(theme_row)

        self.theme_desc_label = QLabel(self)
        self.theme_desc_label.setStyleSheet("color: #A0C0FF; font-size: 11px; font-style: italic;")
        theme_layout.addWidget(self.theme_desc_label)

        layout.addWidget(theme_group)

        form_group = QGroupBox("Transparencia y Fondo de la Ventana")
        form_layout = QFormLayout(form_group)
        form_layout.setSpacing(12)

        # 100% Opaque Mode Checkbox
        self.chk_opaque_mode = QCheckBox("Modo 100% Opaco (Fondo negro sólido sin transparencia)", self)
        self.chk_opaque_mode.setStyleSheet("color: #FFE600; font-weight: bold; font-size: 11px;")
        self.chk_opaque_mode.toggled.connect(self._on_opaque_mode_toggled)
        form_layout.addRow("", self.chk_opaque_mode)

        opacity_layout = QHBoxLayout()
        self.opacity_spin = QSpinBox(self)
        self.opacity_spin.setRange(20, 100)
        self.opacity_spin.setSuffix("%")
        self.opacity_spin.setValue(int(self.config.ui.window_opacity * 100))

        self.opacity_slider_dlg = QSlider(Qt.Orientation.Horizontal, self)
        self.opacity_slider_dlg.setRange(20, 100)
        self.opacity_slider_dlg.setValue(int(self.config.ui.window_opacity * 100))
        self.opacity_slider_dlg.valueChanged.connect(self.opacity_spin.setValue)
        self.opacity_spin.valueChanged.connect(self.opacity_slider_dlg.setValue)

        opacity_layout.addWidget(self.opacity_spin)
        opacity_layout.addWidget(self.opacity_slider_dlg)
        self.opacity_label_row = QLabel("Opacidad en modo translúcido:")
        form_layout.addRow(self.opacity_label_row, opacity_layout)

        info_label = QLabel(
            "💡 Consejo: El 'Modo 100% Opaco' elimina cualquier transparencia y utiliza un fondo negro "
            "completamente sólido, ideal para máxima legibilidad si hay texto o videos brillantes detrás.\n"
            "Si prefieres ver a través de la ventana, desactiva el modo opaco y ajusta la opacidad deseada."
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: #A0C0FF; font-size: 11px; margin-top: 6px;")
        form_layout.addRow("", info_label)

        layout.addWidget(form_group)

        # Companion Notes Panel Settings (RAM-only / HIPAA)
        notes_group = QGroupBox("📝 Panel de Notas Rápidas (Solo en RAM / HIPAA)")
        notes_layout = QFormLayout(notes_group)
        notes_layout.setSpacing(8)

        self.chk_notes_enabled = QCheckBox("Mostrar ventana de notas en este modo", self)
        self.chk_notes_enabled.setStyleSheet("color: #EEEEEE; font-weight: bold; font-size: 11px;")
        notes_layout.addRow("", self.chk_notes_enabled)

        self.notes_mode_combo = QComboBox(self)
        self.notes_mode_combo.addItem("📌 Acoplada a la izquierda", NOTES_MODE_DOCK_LEFT)
        self.notes_mode_combo.addItem("📌 Acoplada a la derecha", NOTES_MODE_DOCK_RIGHT)
        self.notes_mode_combo.addItem("🪟 Ventana flotante independiente", NOTES_MODE_FLOATING)
        notes_layout.addRow("Posición de la ventana:", self.notes_mode_combo)

        self.notes_font_spin = QSpinBox(self)
        self.notes_font_spin.setRange(9, 36)
        self.notes_font_spin.setSuffix(" pt")
        self.notes_font_spin.setValue(int(getattr(self.config.ui, "notes_font_size", 13)))
        notes_layout.addRow("Tamaño de fuente (notas):", self.notes_font_spin)

        notes_hint = QLabel(
            "El texto de las notas vive exclusivamente en memoria RAM y se borra al cerrar la app. "
            "También puedes usar Ctrl + rueda del mouse dentro de las notas para cambiar el zoom."
        )
        notes_hint.setWordWrap(True)
        notes_hint.setStyleSheet("color: #A0C0FF; font-size: 11px;")
        notes_layout.addRow("", notes_hint)

        layout.addWidget(notes_group)
        layout.addStretch(1)

    def _setup_audio_tab(self):
        tab_outer_layout = QVBoxLayout(self.tab_audio)
        tab_outer_layout.setContentsMargins(4, 4, 4, 4)

        scroll = QScrollArea(self.tab_audio)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; } QScrollArea > QWidget > QWidget { background: transparent; }")

        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)
        layout.setSpacing(10)

        # Quick Usage Profiles
        profile_group = QGroupBox("Perfiles Rápidos de Uso")
        profile_layout = QHBoxLayout(profile_group)
        profile_layout.setSpacing(10)

        self.btn_profile_medical = QPushButton("🩺 Perfil Médico (EN/ES)")
        self.btn_profile_medical.setToolTip("2 columnas EN/ES, detección automática y vocabulario médico activo")
        self.btn_profile_medical.clicked.connect(self._apply_medical_profile)
        profile_layout.addWidget(self.btn_profile_medical)

        self.btn_profile_universal = QPushButton("🎬 Perfil Video / Otros Idiomas")
        self.btn_profile_universal.setToolTip("Columna única y desactiva el prompt médico sin borrarlo (ideal para japonés u otros videos)")
        self.btn_profile_universal.clicked.connect(self._apply_universal_video_profile)
        profile_layout.addWidget(self.btn_profile_universal)

        layout.addWidget(profile_group)

        form_group = QGroupBox("Dispositivo de Loopback y Motor Whisper")
        form_layout = QFormLayout(form_group)
        form_layout.setSpacing(8)

        # Loopback Device Selector
        self.audio_combo = QComboBox(self)
        self.audio_combo.addItem("🔊 Altavoces / Salida Predeterminada de Windows", None)
        devices = list_loopback_devices()
        for dev_id, dev_name in devices:
            self.audio_combo.addItem(f"🎧 {dev_name}", dev_name)
        form_layout.addRow("Dispositivo Loopback:", self.audio_combo)

        # Whisper Model Selector
        self.model_combo = QComboBox(self)
        self.model_combo.addItem("⚡ large-v3-turbo (Recomendado - Máxima precisión GPU)", "large-v3-turbo")
        self.model_combo.addItem("🚀 medium (Muy rápido)", "medium")
        self.model_combo.addItem("🔹 small (Ligero)", "small")
        form_layout.addRow("Modelo Whisper:", self.model_combo)

        # Whisper Input Language Selector
        self.whisper_lang_combo = QComboBox(self)
        self.whisper_lang_combo.addItem("🌐 Automático (Detectar idioma)", None)
        for code, _, _, _ in SUPPORTED_LANGUAGES:
            self.whisper_lang_combo.addItem(format_language_option(code), code)
        form_layout.addRow("Idioma del Audio:", self.whisper_lang_combo)

        # Whisper Task Selector (Transcribe vs Native Translate to English)
        self.whisper_task_combo = QComboBox(self)
        self.whisper_task_combo.addItem("📝 Transcribir (idioma original)", "transcribe")
        self.whisper_task_combo.addItem("🌐 Traducir directo a Inglés (Whisper nativo GPU)", "translate")
        form_layout.addRow("Modo de Whisper:", self.whisper_task_combo)

        layout.addWidget(form_group)

        # Medical Prompt Editor with non-destructive enable/disable toggle
        prompt_group = QGroupBox("Prompt de Contexto / Vocabulario Especializado")
        prompt_layout = QVBoxLayout(prompt_group)
        prompt_layout.setSpacing(6)

        self.chk_use_prompt = QCheckBox(
            "Activar vocabulario especializado (desactívalo para videos en otros idiomas)"
        )
        self.chk_use_prompt.setStyleSheet("color: #FFE600; font-weight: bold; font-size: 11px;")
        prompt_layout.addWidget(self.chk_use_prompt)

        self.prompt_edit = QPlainTextEdit(self)
        self.prompt_edit.setFixedHeight(78)
        self.prompt_edit.setPlainText(self.config.whisper.initial_prompt)
        self.chk_use_prompt.toggled.connect(self.prompt_edit.setEnabled)
        prompt_layout.addWidget(self.prompt_edit)

        layout.addWidget(prompt_group)

        # Argos Translate Multilingual Options & Downloader
        argos_group = QGroupBox("Traducción Offline (Argos Translate)")
        argos_layout = QFormLayout(argos_group)
        argos_layout.setSpacing(8)

        self.trans_target_combo = QComboBox(self)
        for code, _, _, _ in SUPPORTED_LANGUAGES:
            self.trans_target_combo.addItem(format_language_option(code), code)
        argos_layout.addRow("Idioma destino (Modo Universal):", self.trans_target_combo)

        self.argos_installed_label = QLabel(self)
        self.argos_installed_label.setWordWrap(True)
        self.argos_installed_label.setStyleSheet("color: #A0C0FF; font-size: 11px;")
        argos_layout.addRow("Paquetes instalados:", self.argos_installed_label)

        dl_row = QHBoxLayout()
        self.argos_download_combo = QComboBox(self)
        for code, _, _, _ in SUPPORTED_LANGUAGES:
            self.argos_download_combo.addItem(format_language_option(code), code)
        dl_row.addWidget(self.argos_download_combo, 1)

        self.btn_download_argos = QPushButton("⬇️ Descargar Paquete")
        self.btn_download_argos.clicked.connect(self._download_selected_argos_pack)
        dl_row.addWidget(self.btn_download_argos)
        argos_layout.addRow("Instalar idioma:", dl_row)

        self.argos_status_label = QLabel("", self)
        self.argos_status_label.setWordWrap(True)
        self.argos_status_label.setStyleSheet("color: #00FF9D; font-size: 11px;")
        argos_layout.addRow("", self.argos_status_label)

        layout.addWidget(argos_group)
        layout.addStretch(1)

        scroll.setWidget(content_widget)
        tab_outer_layout.addWidget(scroll)

    def _setup_logs_tab(self):
        layout = QVBoxLayout(self.tab_logs)
        layout.setSpacing(8)

        log_label = QLabel("Registro de eventos y diagnóstico en tiempo real (Modo Debug):")
        log_label.setStyleSheet("color: #CCCCCC; font-size: 11px;")
        layout.addWidget(log_label)

        self.log_text = QPlainTextEdit(self)
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("background-color: #0A0C10; color: #00FF9D; font-family: Consolas, monospace; font-size: 11px;")
        layout.addWidget(self.log_text)

        self.log_handler = InAppLogHandler(self.log_text)
        self.log_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))
        logging.getLogger().addHandler(self.log_handler)

        btn_log_layout = QHBoxLayout()
        self.btn_copy_logs = QPushButton("📋 Copiar Registros")
        self.btn_copy_logs.clicked.connect(lambda: self.log_text.selectAll() or self.log_text.copy())
        btn_log_layout.addWidget(self.btn_copy_logs)

        self.btn_clear_logs = QPushButton("🗑️ Limpiar Registros")
        self.btn_clear_logs.clicked.connect(self.log_text.clear)
        btn_log_layout.addWidget(self.btn_clear_logs)
        btn_log_layout.addStretch(1)

        layout.addLayout(btn_log_layout)

    def _apply_dialog_styles(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #16181F;
                color: #FFFFFF;
            }
            QTabWidget::pane {
                border: 1px solid #2D313F;
                background-color: #1C1E27;
                border-radius: 8px;
            }
            QTabBar::tab {
                background-color: #12141B;
                color: #A0A5B5;
                padding: 8px 16px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                margin-right: 3px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background-color: #1C1E27;
                color: #FFE600;
                border-bottom: 2px solid #FFE600;
            }
            QGroupBox {
                font-weight: bold;
                color: #FFE600;
                border: 1px solid #2D313F;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 12px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 4px;
            }
            QLabel {
                color: #DDDDDD;
            }
            QRadioButton {
                color: #EEEEEE;
                font-weight: bold;
                font-size: 11px;
            }
            QRadioButton::indicator:checked {
                background-color: #FFE600;
                border: 2px solid #FFFFFF;
                border-radius: 6px;
            }
            QComboBox, QFontComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit {
                background-color: #0F1117;
                color: #FFFFFF;
                border: 1px solid #34384B;
                border-radius: 4px;
                padding: 4px;
                selection-background-color: #FFE600;
                selection-color: #000000;
            }
            QPushButton {
                background-color: #282C3A;
                color: #FFFFFF;
                border: 1px solid #3E4459;
                border-radius: 5px;
                padding: 6px 14px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #363C4E;
                border-color: #FFE600;
            }
            #btnSave {
                background-color: #FFE600;
                color: #000000;
                font-weight: bold;
                border: none;
            }
            #btnSave:hover {
                background-color: #FFF04D;
            }
        """)

    def _load_values_to_ui(self):
        if self.config.ui.view_mode == "single":
            self.radio_single.setChecked(True)
        else:
            self.radio_split.setChecked(True)

        left_lang = normalize_lang_code(getattr(self.config.ui, "dual_left_lang", "en")) or "en"
        right_lang = normalize_lang_code(getattr(self.config.ui, "dual_right_lang", "es")) or "es"
        if left_lang == right_lang:
            right_lang = "es" if left_lang != "es" else "en"
        self._set_dual_lang_combos(left_lang, right_lang)

        current_theme_id = getattr(self.config.ui, "theme", "cyberpunk")
        idx = self.theme_combo.findData(current_theme_id)
        if idx >= 0:
            self.theme_combo.blockSignals(True)
            self.theme_combo.setCurrentIndex(idx)
            self.theme_combo.blockSignals(False)
        theme = get_theme(current_theme_id)
        self.theme_desc_label.setText(f"ℹ️ {theme['description']}")

        self.font_combo.setCurrentFont(QFont(self.config.ui.font_family))
        self.size_spin.setValue(self.config.ui.default_font_size)
        self.trans_size_spin.setValue(getattr(self.config.ui, "translation_font_size", 16))
        self.spacing_spin.setValue(self.config.ui.line_spacing)
        self.selected_en_color = self.config.ui.en_text_color
        self.selected_es_color = self.config.ui.es_text_color
        self.selected_single_color = self.config.ui.text_color

        is_opaque = getattr(self.config.ui, "opaque_mode", False)
        self.chk_opaque_mode.setChecked(is_opaque)
        self._on_opaque_mode_toggled(is_opaque)
        self.opacity_spin.setValue(int(self.config.ui.window_opacity * 100))

        self.chk_notes_enabled.setChecked(bool(getattr(self.config.ui, "notes_enabled", True)))
        n_mode = normalize_notes_mode(getattr(self.config.ui, "notes_mode", NOTES_MODE_DOCK_LEFT))
        idx = self.notes_mode_combo.findData(n_mode)
        if idx >= 0:
            self.notes_mode_combo.setCurrentIndex(idx)
        self.notes_font_spin.setValue(int(getattr(self.config.ui, "notes_font_size", 13)))

        if self.config.audio.device_name:
            idx = self.audio_combo.findData(self.config.audio.device_name)
            if idx >= 0:
                self.audio_combo.setCurrentIndex(idx)

        idx = self.model_combo.findData(self.config.whisper.model_size)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)

        w_lang = normalize_lang_code(getattr(self.config.whisper, "language", None)) or None
        idx = self.whisper_lang_combo.findData(w_lang)
        self.whisper_lang_combo.setCurrentIndex(idx if idx >= 0 else 0)

        w_task = getattr(self.config.whisper, "task", "transcribe") or "transcribe"
        idx = self.whisper_task_combo.findData(w_task)
        self.whisper_task_combo.setCurrentIndex(idx if idx >= 0 else 0)

        use_prompt = getattr(self.config.whisper, "use_initial_prompt", True)
        self.prompt_edit.setPlainText(self.config.whisper.initial_prompt)
        self.chk_use_prompt.setChecked(use_prompt)
        self.prompt_edit.setEnabled(use_prompt)

        target_lang = normalize_lang_code(getattr(self.config.ui, "translation_target_lang", "es")) or "es"
        idx = self.trans_target_combo.findData(target_lang)
        if idx >= 0:
            self.trans_target_combo.setCurrentIndex(idx)

        self._refresh_argos_installed_label()
        self._update_dual_lang_labels()
        self._update_mode_visibility()

    def _set_dual_lang_combos(self, left_lang: str, right_lang: str):
        self.dual_left_combo.blockSignals(True)
        self.dual_right_combo.blockSignals(True)
        l_idx = self.dual_left_combo.findData(left_lang)
        r_idx = self.dual_right_combo.findData(right_lang)
        self.dual_left_combo.setCurrentIndex(l_idx if l_idx >= 0 else 0)
        self.dual_right_combo.setCurrentIndex(r_idx if r_idx >= 0 else 1)
        self._prev_dual_left = self.dual_left_combo.currentData()
        self._prev_dual_right = self.dual_right_combo.currentData()
        self.dual_left_combo.blockSignals(False)
        self.dual_right_combo.blockSignals(False)

    def _on_dual_langs_changed(self, side: str):
        left = self.dual_left_combo.currentData()
        right = self.dual_right_combo.currentData()
        if left == right:
            if side == "left":
                swap_target = self._prev_dual_left if self._prev_dual_left != left else ("es" if left != "es" else "en")
                self.dual_right_combo.blockSignals(True)
                idx = self.dual_right_combo.findData(swap_target)
                if idx >= 0:
                    self.dual_right_combo.setCurrentIndex(idx)
                self.dual_right_combo.blockSignals(False)
            else:
                swap_target = self._prev_dual_right if self._prev_dual_right != right else ("en" if right != "en" else "es")
                self.dual_left_combo.blockSignals(True)
                idx = self.dual_left_combo.findData(swap_target)
                if idx >= 0:
                    self.dual_left_combo.setCurrentIndex(idx)
                self.dual_left_combo.blockSignals(False)
        self._prev_dual_left = self.dual_left_combo.currentData()
        self._prev_dual_right = self.dual_right_combo.currentData()
        self._update_dual_lang_labels()

    def _update_dual_lang_labels(self):
        left = self.dual_left_combo.currentData() or "en"
        right = self.dual_right_combo.currentData() or "es"
        if (left, right) == ("en", "es"):
            self.en_color_sample.setText("  🇺🇸 English (Doctor)  ")
            self.es_color_sample.setText("  🇪🇸 Español (Paciente)  ")
            self.preview_en.setPlainText("🇺🇸 DOCTOR:\nAre you experiencing any shortness of breath?")
            self.preview_es.setPlainText("🇪🇸 PACIENTE:\nSí, me falta el aire cuando subo escaleras.")
        else:
            l_flag, l_name, _ = get_language_info(left)
            r_flag, r_name, _ = get_language_info(right)
            self.en_color_sample.setText(f"  {l_flag} {l_name} (Col. Izq)  ")
            self.es_color_sample.setText(f"  {r_flag} {r_name} (Col. Der)  ")
            self.preview_en.setPlainText(f"{l_flag} {l_name.upper()}:\nEjemplo de subtítulo columna izquierda...")
            self.preview_es.setPlainText(f"{r_flag} {r_name.upper()}:\nEjemplo de subtítulo columna derecha...")

    def _apply_medical_profile(self):
        """Configures 2-column EN/ES medical interpretation profile."""
        self.radio_split.setChecked(True)
        self._set_dual_lang_combos("en", "es")
        self._update_dual_lang_labels()
        self.whisper_lang_combo.setCurrentIndex(0)  # Auto
        idx_t = self.whisper_task_combo.findData("transcribe")
        if idx_t >= 0:
            self.whisper_task_combo.setCurrentIndex(idx_t)
        self.chk_use_prompt.setChecked(True)

    def _apply_universal_video_profile(self):
        """Configures single-column universal video profile without clearing the medical prompt."""
        self.radio_single.setChecked(True)
        self.chk_use_prompt.setChecked(False)

    def _refresh_argos_installed_label(self):
        if not is_translation_available():
            self.argos_installed_label.setText("argostranslate no instalado.")
            self.btn_download_argos.setEnabled(False)
            return
        langs = get_installed_argos_languages()
        if langs:
            formatted = ", ".join(f"{get_language_info(c)[0]} {c.upper()}" for c in langs)
            self.argos_installed_label.setText(formatted)
        else:
            self.argos_installed_label.setText("Ninguno instalado aún.")
        self.btn_download_argos.setEnabled(not self._is_downloading_argos)

    def _download_selected_argos_pack(self):
        if self._is_downloading_argos:
            return
        code = self.argos_download_combo.currentData()
        if not code:
            return
        self._is_downloading_argos = True
        self.btn_download_argos.setEnabled(False)
        self.argos_status_label.setStyleSheet("color: #FFE600; font-size: 11px;")
        self.argos_status_label.setText(f"⏳ Descargando paquete para {code.upper()}...")

        def _worker():
            ok, msg = download_argos_language_pack(
                code,
                progress_callback=lambda m: self._argos_download_progress_signal.emit(m),
            )
            self._argos_download_finished_signal.emit(ok, msg)

        threading.Thread(target=_worker, daemon=True, name="ArgosDownloader").start()

    def _on_argos_download_progress(self, message: str):
        self.argos_status_label.setText(f"⏳ {message}")

    def _on_argos_download_finished(self, success: bool, message: str):
        self._is_downloading_argos = False
        self.argos_status_label.setStyleSheet(
            "color: #00FF9D; font-size: 11px;" if success else "color: #FF6B6B; font-size: 11px;"
        )
        self.argos_status_label.setText(("✅ " if success else "⚠️ ") + message)
        self._refresh_argos_installed_label()

    def _on_mode_toggled(self, button, checked):
        if checked:
            self.current_view_mode = "split" if button == self.radio_split else "single"
            self._update_mode_visibility()
            self._update_preview()

    def _update_mode_visibility(self):
        is_split = (self.current_view_mode == "split")
        self.preview_en.setVisible(is_split)
        self.preview_es.setVisible(is_split)
        self.preview_single.setVisible(not is_split)
        if hasattr(self, "dual_langs_row_widget"):
            self.dual_langs_row_widget.setVisible(is_split)

    def _on_font_changed(self, font: QFont):
        self._update_preview()

    def _on_size_changed(self, size: int):
        self._update_preview()

    def _on_trans_size_changed(self, size: int):
        self._update_preview()

    def _on_spacing_changed(self, spacing: float):
        self._update_preview()

    def _on_opaque_mode_toggled(self, checked: bool):
        self.opacity_spin.setEnabled(not checked)
        self.opacity_slider_dlg.setEnabled(not checked)
        if hasattr(self, 'opacity_label_row'):
            self.opacity_label_row.setStyleSheet("color: #777777;" if checked else "color: #DDDDDD;")
        if not checked and self.opacity_spin.value() >= 100:
            self.opacity_spin.setValue(84)

    def _on_theme_combo_changed(self, index: int):
        theme_id = self.theme_combo.currentData()
        if not theme_id:
            return
        theme = get_theme(theme_id)
        if hasattr(self, 'theme_desc_label'):
            self.theme_desc_label.setText(f"ℹ️ {theme['description']}")
        self.selected_en_color = theme["en_color"]
        self.selected_es_color = theme["es_color"]
        self.selected_single_color = theme["single_color"]
        self.font_combo.setCurrentFont(QFont(theme["font_family"]))
        self.en_color_sample.setStyleSheet(f"background-color: #0A0C10; color: {self.selected_en_color}; font-weight: bold; padding: 4px; border-radius: 4px;")
        self.es_color_sample.setStyleSheet(f"background-color: #0A0C10; color: {self.selected_es_color}; font-weight: bold; padding: 4px; border-radius: 4px;")
        self.single_color_sample.setStyleSheet(f"background-color: #0A0C10; color: {self.selected_single_color}; font-weight: bold; padding: 4px; border-radius: 4px;")
        if theme.get("is_retro_win98", False):
            self.chk_opaque_mode.setChecked(True)
        self._update_preview()

    def _pick_en_color(self):
        color = QColorDialog.getColor(QColor(self.selected_en_color), self, "Seleccionar Color para Inglés")
        if color.isValid():
            self.selected_en_color = color.name()
            self.en_color_sample.setStyleSheet(f"background-color: #0A0C10; color: {self.selected_en_color}; font-weight: bold; padding: 4px; border-radius: 4px;")
            self._update_preview()

    def _pick_es_color(self):
        color = QColorDialog.getColor(QColor(self.selected_es_color), self, "Seleccionar Color para Español")
        if color.isValid():
            self.selected_es_color = color.name()
            self.es_color_sample.setStyleSheet(f"background-color: #0A0C10; color: {self.selected_es_color}; font-weight: bold; padding: 4px; border-radius: 4px;")
            self._update_preview()

    def _pick_single_color(self):
        color = QColorDialog.getColor(QColor(self.selected_single_color), self, "Seleccionar Color Modo Universal")
        if color.isValid():
            self.selected_single_color = color.name()
            self.single_color_sample.setStyleSheet(f"background-color: #0A0C10; color: {self.selected_single_color}; font-weight: bold; padding: 4px; border-radius: 4px;")
            self._update_preview()

    def _update_preview(self):
        font_family = self.font_combo.currentFont().family()
        font_size = self.size_spin.value()
        line_spacing = self.spacing_spin.value()
        line_height_pct = int(line_spacing * 100)

        theme_id = self.theme_combo.currentData() if hasattr(self, 'theme_combo') else getattr(self.config.ui, "theme", "cyberpunk")
        theme = get_theme(theme_id)
        is_win98 = theme.get("is_retro_win98", False)

        preview_bg = "#FFFFFF" if is_win98 else "rgba(16, 18, 22, 0.9)"
        preview_border = "2px solid #808080" if is_win98 else f"1px solid {theme.get('border_color', 'rgba(0, 229, 255, 0.3)')}"
        preview_radius = "0px" if is_win98 else "6px"

        self.preview_en.setStyleSheet(f"""
            QTextEdit {{
                background-color: {preview_bg};
                color: {self.selected_en_color};
                font-family: '{font_family}', sans-serif;
                font-size: {font_size}px;
                font-weight: 600;
                line-height: {line_height_pct}%;
                border: {preview_border};
                border-radius: {preview_radius};
                padding: 6px;
            }}
        """)
        self.preview_es.setStyleSheet(f"""
            QTextEdit {{
                background-color: {preview_bg};
                color: {self.selected_es_color};
                font-family: '{font_family}', sans-serif;
                font-size: {font_size}px;
                font-weight: 600;
                line-height: {line_height_pct}%;
                border: {preview_border};
                border-radius: {preview_radius};
                padding: 6px;
            }}
        """)
        self.preview_single.setStyleSheet(f"""
            QTextEdit {{
                background-color: {preview_bg};
                color: {self.selected_single_color};
                font-family: '{font_family}', sans-serif;
                font-size: {font_size}px;
                font-weight: 600;
                line-height: {line_height_pct}%;
                border: {preview_border};
                border-radius: {preview_radius};
                padding: 6px;
            }}
        """)

    def _restore_defaults(self):
        mode_name = self._mode_meta["name"]
        reply = QMessageBox.question(
            self, "Restaurar Predeterminados",
            f"¿Deseas restaurar los valores predeterminados del modo '{mode_name}'?\n"
            "(Tu otro modo guardado permanecerá intacto.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.config.reset_active_mode_defaults()
            self.selected_en_color = self.config.ui.en_text_color
            self.selected_es_color = self.config.ui.es_text_color
            self.selected_single_color = self.config.ui.text_color
            self.current_view_mode = self.config.ui.view_mode
            self._load_values_to_ui()
            self._update_preview()

    def _save_and_apply(self):
        theme_id = self.theme_combo.currentData()
        theme = get_theme(theme_id)
        self.config.ui.theme = theme_id
        self.config.ui.background_color = theme["background_color"]
        self.config.ui.border_color = theme["border_color"]
        self.config.ui.secondary_text_color = theme["secondary_text_color"]

        self.config.ui.view_mode = self.current_view_mode
        self.config.ui.dual_left_lang = self.dual_left_combo.currentData() or "en"
        self.config.ui.dual_right_lang = self.dual_right_combo.currentData() or "es"
        self.config.ui.translation_target_lang = self.trans_target_combo.currentData() or "es"
        self.config.ui.font_family = self.font_combo.currentFont().family()
        self.config.ui.default_font_size = self.size_spin.value()
        self.config.ui.translation_font_size = self.trans_size_spin.value()
        self.config.ui.line_spacing = self.spacing_spin.value()
        self.config.ui.en_text_color = self.selected_en_color
        self.config.ui.es_text_color = self.selected_es_color
        self.config.ui.text_color = self.selected_single_color
        self.config.ui.opaque_mode = self.chk_opaque_mode.isChecked()
        self.config.ui.window_opacity = self.opacity_spin.value() / 100.0
        self.config.ui.notes_enabled = self.chk_notes_enabled.isChecked()
        self.config.ui.notes_mode = self.notes_mode_combo.currentData() or NOTES_MODE_DOCK_LEFT
        self.config.ui.notes_font_size = self.notes_font_spin.value()

        self.config.audio.device_name = self.audio_combo.currentData()
        self.config.whisper.model_size = self.model_combo.currentData()
        self.config.whisper.language = self.whisper_lang_combo.currentData()
        self.config.whisper.task = self.whisper_task_combo.currentData() or "transcribe"
        self.config.whisper.use_initial_prompt = self.chk_use_prompt.isChecked()
        self.config.whisper.initial_prompt = self.prompt_edit.toPlainText().strip()

        self.config.save_to_json()
        self.settings_saved_signal.emit(self.config)
        self.accept()
