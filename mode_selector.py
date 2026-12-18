"""
Startup Mode Selector Dialog for Live Captions.
Allows the user to choose between 'Interpretación' and 'Videos' before starting
the audio/Whisper engine, keeping each mode's layout, window geometry, language,
prompt toggle, and visual appearance completely independent.
"""
from typing import Optional
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QWidget
)

from config import (
    AppConfig,
    ModeProfile,
    MODE_INTERPRETATION,
    MODE_VIDEOS,
    MODE_ORDER,
    get_mode_meta,
)
from languages import get_language_info, normalize_lang_code
from themes import get_theme


def format_profile_summary_lines(mode_id: str, profile: ModeProfile) -> list[str]:
    """Builds concise human-readable summary lines describing a mode profile."""
    # 1. Columns & languages
    if profile.view_mode == "split":
        left = normalize_lang_code(profile.dual_left_lang) or "en"
        right = normalize_lang_code(profile.dual_right_lang) or "es"
        l_flag, _, l_short = get_language_info(left)
        r_flag, _, r_short = get_language_info(right)
        view_line = f"Vista: 2 columnas ({l_flag} {l_short} / {r_flag} {r_short})"
    else:
        view_line = "Vista: Columna única"

    # 2. Whisper language & task
    w_lang = normalize_lang_code(profile.whisper_language)
    if w_lang:
        w_flag, w_name, _ = get_language_info(w_lang)
        lang_text = f"{w_flag} {w_name}"
    else:
        lang_text = "🌐 Automático"
    task_text = "Traducir → EN" if profile.whisper_task == "translate" else "Transcribir"
    lang_line = f"Idioma: {lang_text} · {task_text}"

    # 3. Medical prompt status
    prompt_line = (
        "Prompt médico: Activo"
        if profile.use_initial_prompt
        else "Prompt médico: Desactivado"
    )

    # 4. Theme, font, opacity
    theme = get_theme(profile.theme)
    opacity_str = "Opaco" if profile.opaque_mode else f"{int(round(profile.window_opacity * 100))}%"
    style_line = f"Tema: {theme['icon']} {theme['name']} · {profile.default_font_size}px · {opacity_str}"

    # 5. Window geometry
    if profile.window_x is not None and profile.window_y is not None:
        geo_line = f"Ventana: {int(profile.default_width)}×{int(profile.default_height)} ({int(profile.window_x)}, {int(profile.window_y)})"
    else:
        pos_hint = "abajo centrada" if mode_id == MODE_VIDEOS else "posición inicial"
        geo_line = f"Ventana: {int(profile.default_width)}×{int(profile.default_height)} ({pos_hint})"

    return [view_line, lang_line, prompt_line, style_line, geo_line]


class ModeCardWidget(QFrame):
    """Clickable summary card representing one application mode."""
    clicked = pyqtSignal(str)

    def __init__(
        self,
        mode_id: str,
        shortcut_key: str,
        profile: ModeProfile,
        is_last_used: bool = False,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.mode_id = mode_id
        self.meta = get_mode_meta(mode_id)
        self.setObjectName("modeCardLast" if is_last_used else "modeCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        # Header row: Icon + Name + shortcut pill
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        title_lbl = QLabel(f"{self.meta['icon']}  {self.meta['name']}", self)
        title_lbl.setObjectName("cardTitle")
        top_row.addWidget(title_lbl)

        top_row.addStretch(1)

        if is_last_used:
            last_badge = QLabel("Último", self)
            last_badge.setObjectName("lastBadge")
            top_row.addWidget(last_badge)

        key_badge = QLabel(f"[{shortcut_key}]", self)
        key_badge.setObjectName("shortcutBadge")
        top_row.addWidget(key_badge)

        layout.addLayout(top_row)

        # Subtitle
        sub_lbl = QLabel(self.meta["subtitle"], self)
        sub_lbl.setObjectName("cardSubtitle")
        layout.addWidget(sub_lbl)

        # Divider
        divider = QFrame(self)
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setObjectName("cardDivider")
        layout.addWidget(divider)

        # Profile details
        for line in format_profile_summary_lines(mode_id, profile):
            detail = QLabel(f"• {line}", self)
            detail.setObjectName("cardDetail")
            detail.setWordWrap(True)
            layout.addWidget(detail)

        layout.addStretch(1)

        # Action button
        self.btn_select = QPushButton(f"Iniciar en {self.meta['name']}", self)
        self.btn_select.setObjectName(
            "cardPrimaryBtn" if mode_id == MODE_INTERPRETATION else "cardSecondaryBtn"
        )
        self.btn_select.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_select.clicked.connect(lambda: self.clicked.emit(self.mode_id))
        layout.addWidget(self.btn_select)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.mode_id)
            event.accept()
            return
        super().mousePressEvent(event)


class ModeSelectorDialog(QDialog):
    """
    Startup launcher dialog asking the user which mode to open:
    'Interpretación' (work) or 'Videos' (YouTube/Twitch/other languages).
    """

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.config = config
        self.config.ensure_profiles()
        self.selected_mode: Optional[str] = None

        self.setWindowTitle("Live Captions — Seleccionar Modo")
        self.setModal(True)
        self.setMinimumWidth(680)
        self.setWindowFlags(
            self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint
        )

        self._setup_ui()
        self._apply_styles()

        # Default focus on Interpretación button so pressing Enter starts work mode right away
        self.cards[MODE_INTERPRETATION].btn_select.setDefault(True)
        self.cards[MODE_INTERPRETATION].btn_select.setFocus()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(14)

        # Header
        header_lbl = QLabel("¿Cómo vas a usar Live Captions hoy?", self)
        header_lbl.setObjectName("dialogHeader")
        root.addWidget(header_lbl)

        desc_lbl = QLabel(
            "Cada modo guarda por separado tamaño y posición de ventana, columnas, "
            "idiomas, prompt médico, tema, fuente y opacidad.",
            self,
        )
        desc_lbl.setObjectName("dialogSubtitle")
        desc_lbl.setWordWrap(True)
        root.addWidget(desc_lbl)

        # Cards row
        cards_row = QHBoxLayout()
        cards_row.setSpacing(14)

        self.cards = {}
        shortcuts = {MODE_INTERPRETATION: "1", MODE_VIDEOS: "2"}
        for mode_id in MODE_ORDER:
            profile = self.config.get_profile(mode_id)
            card = ModeCardWidget(
                mode_id=mode_id,
                shortcut_key=shortcuts[mode_id],
                profile=profile,
                is_last_used=(self.config.active_mode == mode_id),
                parent=self,
            )
            card.clicked.connect(self._select_mode)
            self.cards[mode_id] = card
            cards_row.addWidget(card, 1)

        root.addLayout(cards_row)

        # Footer row
        footer_row = QHBoxLayout()
        footer_row.setSpacing(10)

        hint_lbl = QLabel(
            "Atajos: [1] Interpretación · [2] Videos · [Esc] Salir  —  "
            "También puedes cambiar de modo luego sin reiniciar Whisper.",
            self,
        )
        hint_lbl.setObjectName("footerHint")
        hint_lbl.setWordWrap(True)
        footer_row.addWidget(hint_lbl, 1)

        btn_cancel = QPushButton("Salir", self)
        btn_cancel.setObjectName("btnCancel")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.clicked.connect(self.reject)
        footer_row.addWidget(btn_cancel)

        root.addLayout(footer_row)

    def _select_mode(self, mode_id: str):
        self.selected_mode = mode_id
        self.accept()

    def keyPressEvent(self, event: QKeyEvent):
        key = event.key()
        if key == Qt.Key.Key_1:
            self._select_mode(MODE_INTERPRETATION)
            return
        if key == Qt.Key.Key_2:
            self._select_mode(MODE_VIDEOS)
            return
        super().keyPressEvent(event)

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #0E1320;
                color: #ECEFF4;
                font-family: 'Segoe UI', sans-serif;
            }
            #dialogHeader {
                color: #FFFFFF;
                font-size: 18px;
                font-weight: 700;
            }
            #dialogSubtitle {
                color: #9AA5B8;
                font-size: 12px;
            }
            #modeCard, #modeCardLast {
                background-color: #161D2F;
                border: 1.5px solid rgba(112, 214, 255, 0.22);
                border-radius: 12px;
            }
            #modeCardLast {
                border: 1.5px solid rgba(112, 214, 255, 0.55);
            }
            #modeCard:hover, #modeCardLast:hover {
                background-color: #1B253B;
                border: 1.5px solid #70D6FF;
            }
            #cardTitle {
                color: #FFFFFF;
                font-size: 16px;
                font-weight: 700;
            }
            #cardSubtitle {
                color: #8FD3FE;
                font-size: 12px;
                font-weight: 600;
            }
            #lastBadge {
                background-color: rgba(112, 214, 255, 0.16);
                color: #70D6FF;
                border: 1px solid rgba(112, 214, 255, 0.45);
                border-radius: 9px;
                padding: 1px 7px;
                font-size: 10px;
                font-weight: 600;
            }
            #shortcutBadge {
                background-color: rgba(255, 255, 255, 0.08);
                color: #CBD5E1;
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 5px;
                padding: 1px 6px;
                font-size: 11px;
                font-weight: 600;
            }
            #cardDivider {
                color: rgba(255, 255, 255, 0.10);
                background-color: rgba(255, 255, 255, 0.10);
                max-height: 1px;
            }
            #cardDetail {
                color: #CBD5E1;
                font-size: 11.5px;
            }
            #cardPrimaryBtn {
                background-color: rgba(112, 214, 255, 0.22);
                color: #FFFFFF;
                border: 1px solid #70D6FF;
                border-radius: 7px;
                padding: 8px 12px;
                font-size: 12.5px;
                font-weight: 700;
                margin-top: 6px;
            }
            #cardPrimaryBtn:hover {
                background-color: rgba(112, 214, 255, 0.38);
            }
            #cardSecondaryBtn {
                background-color: rgba(255, 209, 102, 0.20);
                color: #FFE599;
                border: 1px solid #FFD166;
                border-radius: 7px;
                padding: 8px 12px;
                font-size: 12.5px;
                font-weight: 700;
                margin-top: 6px;
            }
            #cardSecondaryBtn:hover {
                background-color: rgba(255, 209, 102, 0.36);
                color: #FFFFFF;
            }
            #footerHint {
                color: #7F8CA3;
                font-size: 11px;
            }
            #btnCancel {
                background-color: rgba(255, 255, 255, 0.07);
                color: #CBD5E1;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 6px;
                padding: 5px 14px;
                font-size: 11.5px;
            }
            #btnCancel:hover {
                background-color: rgba(230, 60, 60, 0.30);
                border-color: rgba(250, 80, 80, 0.7);
                color: #FFFFFF;
            }
        """)
