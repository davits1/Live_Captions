"""
PyQt6 Floating Subtitle Overlay for Real-Time Medical Live Captions & Universal Subtitling.
Features:
- Switchable View Mode: Dual-Pane Split-View (Doctor EN vs Patient ES) OR Single-Column Universal.
- Frameless, Always-on-Top, Semi-Transparent, Draggable, Resizable, No Focus-Stealing.
- Dynamic Typography & Line-Height, Win32 Clipboard Integration, Engine Controls, and Settings Modal.
- Optional Contextual Translation Panel (Offline / HIPAA-compliant via Argos Translate).
- Guaranteed Clean Exit with Force Quit & VRAM release on close.
"""
import sys
import os
import re
import logging
import threading
import gc
from typing import Optional, List, Tuple
from PyQt6.QtCore import Qt, QPoint, QRect, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QColor, QTextCursor, QTextBlockFormat, QKeySequence, QCloseEvent
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QPlainTextEdit, QSizeGrip, QFrame, QMenu
)

try:
    import win32clipboard
except ImportError:
    win32clipboard = None

from config import (
    AppConfig,
    UIConfig,
    DEFAULT_CONFIG,
    MODE_ORDER,
    MODE_VIDEOS,
    NOTES_MODE_DOCK_LEFT,
    NOTES_MODE_DOCK_RIGHT,
    NOTES_MODE_FLOATING,
    get_mode_meta,
    normalize_mode_id,
    normalize_notes_mode,
)
from languages import get_language_info, normalize_lang_code
from settings_dialog import SettingsDialog
from translator import OfflineTranslator, TurnAccumulator, is_translation_available, are_language_packs_installed
from themes import THEMES, get_theme, generate_theme_qss
from notes_window import NotesWindow

logger = logging.getLogger("GUI")


def set_windows_clipboard_text(text: str) -> bool:
    """Sets text to Windows clipboard using win32clipboard with PyQt fallback."""
    if not text:
        return False

    # 1. Try PyQt6 clipboard
    try:
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(text)
    except Exception as e:
        logger.warning(f"PyQt clipboard error: {e}")

    # 2. Try native Windows Win32 clipboard (100% reliable across all processes)
    if win32clipboard is not None:
        try:
            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(text, win32clipboard.CF_UNICODETEXT)
            win32clipboard.CloseClipboard()
            return True
        except Exception as e:
            logger.warning(f"Win32 clipboard error: {e}")
            try:
                win32clipboard.CloseClipboard()
            except Exception:
                pass

    return True


class CaptionDisplayEdit(QPlainTextEdit):
    """
    Custom read-only text view with line spacing support, mouse text selection,
    Ctrl+C copying, and smart auto-scrolling with a floating 'Scroll to Bottom' button.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse |
            Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setFrameShape(QFrame.Shape.NoFrame)

        # Smart Auto-Scroll State
        self._auto_scroll = True
        self._is_programmatic_scroll = False
        self._draft_position = -1
        self._last_committed_position = -1

        # Floating "Scroll to Bottom" pill button (child of viewport)
        self.btn_scroll_bottom = QPushButton("⬇ Ir al final", self.viewport())
        self.btn_scroll_bottom.setObjectName("btnScrollBottom")
        self.btn_scroll_bottom.setToolTip("Ir al final y reactivar auto-scroll")
        self.btn_scroll_bottom.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_scroll_bottom.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_scroll_bottom.clicked.connect(self.scroll_to_bottom)
        self.btn_scroll_bottom.hide()

        # Connect scrollbar value changes
        self.verticalScrollBar().valueChanged.connect(self._on_scroll_value_changed)

    def _on_scroll_value_changed(self, value: int):
        """Tracks user scroll position to disable/enable auto-scroll smartly."""
        if self._is_programmatic_scroll:
            return

        scrollbar = self.verticalScrollBar()
        max_val = scrollbar.maximum()

        # If at or near bottom (within 8px tolerance), keep auto-scroll active
        if max_val <= 0 or value >= max_val - 8:
            self._auto_scroll = True
            if self.btn_scroll_bottom.isVisible():
                self.btn_scroll_bottom.hide()
        else:
            # User scrolled up: disable auto-scroll and display the scroll-to-bottom button
            self._auto_scroll = False
            self._update_scroll_button_position()
            if not self.btn_scroll_bottom.isVisible():
                self.btn_scroll_bottom.show()
                self.btn_scroll_bottom.raise_()

    def scroll_to_bottom(self):
        """Immediately scrolls to the bottom and re-enables auto-scroll."""
        self._auto_scroll = True
        self.btn_scroll_bottom.hide()
        scrollbar = self.verticalScrollBar()
        self._is_programmatic_scroll = True
        try:
            scrollbar.setValue(scrollbar.maximum())
        finally:
            self._is_programmatic_scroll = False

    def _update_scroll_button_position(self):
        """Positions the floating button at the bottom right of the viewport."""
        if not hasattr(self, 'btn_scroll_bottom'):
            return
        vp = self.viewport()
        btn_w = 104
        btn_h = 24
        x = max(6, vp.width() - btn_w - 10)
        y = max(6, vp.height() - btn_h - 8)
        self.btn_scroll_bottom.setGeometry(x, y, btn_w, btn_h)
        self.btn_scroll_bottom.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_scroll_button_position()
        if self._auto_scroll:
            scrollbar = self.verticalScrollBar()
            self._is_programmatic_scroll = True
            try:
                scrollbar.setValue(scrollbar.maximum())
            finally:
                self._is_programmatic_scroll = False

    def showEvent(self, event):
        super().showEvent(event)
        self._update_scroll_button_position()

    def clear(self):
        super().clear()
        self._draft_position = -1
        self._last_committed_position = -1
        self._auto_scroll = True
        if hasattr(self, 'btn_scroll_bottom'):
            self.btn_scroll_bottom.hide()

    def keyPressEvent(self, event):
        """Intercepts Ctrl+C / Ctrl+Insert to reliably copy selected text."""
        if event.matches(QKeySequence.StandardKey.Copy):
            selected_text = self.textCursor().selectedText()
            if selected_text:
                clean_text = selected_text.replace('\u2029', '\n').replace('⏳ ', '')
                set_windows_clipboard_text(clean_text)
                event.accept()
                return
        super().keyPressEvent(event)

    def append_caption(self, text: str, line_spacing_multiplier: float = 1.30):
        """
        Appends permanent text with custom block line-height.
        If an in-progress draft was active, replaces it smoothly.
        If auto-scroll is active, scrolls to bottom.
        If user scrolled up, preserves their reading position.
        """
        scrollbar = self.verticalScrollBar()
        was_at_bottom = self._auto_scroll
        saved_scroll_val = scrollbar.value()

        self._is_programmatic_scroll = True
        try:
            cursor = QTextCursor(self.document())
            # If an active draft was present, replace it cleanly
            if self._draft_position != -1:
                cursor.setPosition(self._draft_position)
                cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
                cursor.removeSelectedText()
                self._draft_position = -1

            cursor.movePosition(QTextCursor.MoveOperation.End)
            self._last_committed_position = cursor.position()

            block_format = QTextBlockFormat()
            block_format.setLineHeight(
                int(line_spacing_multiplier * 100),
                QTextBlockFormat.LineHeightTypes.ProportionalHeight.value
            )
            block_format.setBottomMargin(10)
            cursor.setBlockFormat(block_format)

            cursor.insertText(text + "\n")
        finally:
            self._is_programmatic_scroll = False

        if was_at_bottom:
            self._auto_scroll = True
            self._is_programmatic_scroll = True
            try:
                scrollbar.setValue(scrollbar.maximum())
            finally:
                self._is_programmatic_scroll = False
            if self.btn_scroll_bottom.isVisible():
                self.btn_scroll_bottom.hide()
        else:
            # User is reading previous text: preserve scroll position
            self._is_programmatic_scroll = True
            try:
                scrollbar.setValue(saved_scroll_val)
            finally:
                self._is_programmatic_scroll = False
            self._update_scroll_button_position()
            if not self.btn_scroll_bottom.isVisible():
                self.btn_scroll_bottom.show()
                self.btn_scroll_bottom.raise_()

    def update_draft_caption(self, text: str, line_spacing_multiplier: float = 1.30):
        """
        Updates the active in-progress draft turn in real time without destroying history.
        Past finalized turns are preserved and smart auto-scrolling is respected.
        """
        if not text or not text.strip():
            self.clear_draft()
            return

        scrollbar = self.verticalScrollBar()
        was_at_bottom = self._auto_scroll
        saved_scroll_val = scrollbar.value()

        self._is_programmatic_scroll = True
        try:
            cursor = QTextCursor(self.document())
            if self._draft_position != -1:
                # Replace existing draft text
                cursor.setPosition(self._draft_position)
                cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
                cursor.removeSelectedText()
            else:
                # Record start of draft at end of document
                cursor.movePosition(QTextCursor.MoveOperation.End)
                self._draft_position = cursor.position()
                self._last_committed_position = -1

            cursor.setPosition(self._draft_position)
            block_format = QTextBlockFormat()
            block_format.setLineHeight(
                int(line_spacing_multiplier * 100),
                QTextBlockFormat.LineHeightTypes.ProportionalHeight.value
            )
            block_format.setBottomMargin(10)
            cursor.setBlockFormat(block_format)
            cursor.insertText(f"⏳ {text.strip()}")
        finally:
            self._is_programmatic_scroll = False

        if was_at_bottom:
            self._auto_scroll = True
            self._is_programmatic_scroll = True
            try:
                scrollbar.setValue(scrollbar.maximum())
            finally:
                self._is_programmatic_scroll = False
            if self.btn_scroll_bottom.isVisible():
                self.btn_scroll_bottom.hide()
        else:
            self._is_programmatic_scroll = True
            try:
                scrollbar.setValue(saved_scroll_val)
            finally:
                self._is_programmatic_scroll = False
            self._update_scroll_button_position()
            if not self.btn_scroll_bottom.isVisible():
                self.btn_scroll_bottom.show()
                self.btn_scroll_bottom.raise_()

    def commit_draft_caption(self, text: str, line_spacing_multiplier: float = 1.30):
        """Finalizes the active draft into permanent history."""
        self.append_caption(text.strip(), line_spacing_multiplier)

    def clear_draft(self):
        """Removes the active draft without adding permanent text."""
        if self._draft_position != -1:
            self._is_programmatic_scroll = True
            try:
                cursor = QTextCursor(self.document())
                cursor.setPosition(self._draft_position)
                cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
                cursor.removeSelectedText()
                self._draft_position = -1
            finally:
                self._is_programmatic_scroll = False

    def reopen_last_caption_as_draft(self, text: str, line_spacing_multiplier: float = 1.30):
        """Converts the most recently committed block back into an active draft."""
        if (
            self._last_committed_position != -1
            and self._last_committed_position < self.document().characterCount()
        ):
            self._draft_position = self._last_committed_position
            self._last_committed_position = -1
        self.update_draft_caption(text, line_spacing_multiplier)


class LiveCaptionsOverlay(QWidget):
    """
    Floating, frameless, transparent, always-on-top window supporting both
    Dual-Pane (bilingual) and Single-Column (universal) live subtitles.
    """
    new_caption_signal = pyqtSignal(str, float, float, str) # text, duration_s, elapsed_s, language
    status_signal = pyqtSignal(str)
    engine_toggle_requested_signal = pyqtSignal(bool)
    settings_changed_signal = pyqtSignal(AppConfig)
    # Internal signal for thread-safe translation panel updates from TurnAccumulator
    _translation_update_signal = pyqtSignal(str, str, str)  # speaker, original, translated
    _translation_reopened_signal = pyqtSignal(str, str, str)
    _translation_finalized_signal = pyqtSignal(str, str, str)
    _translation_loaded_signal = pyqtSignal(bool, str)     # success, error_message (for lazy load)

    def __init__(self, config: AppConfig = DEFAULT_CONFIG):
        super().__init__()
        self.config = config
        self._is_dragging = False
        self._drag_position = QPoint()
        self._is_engine_running = True
        self._current_font_size = self.config.ui.default_font_size
        self._current_trans_font_size = getattr(self.config.ui, "translation_font_size", 16)
        self._dialogue_history: List[Tuple[str, str]] = []
        self._translation_history: List[Tuple[str, str, str]] = []  # (speaker, original, translated)

        # Always start with translation disabled on launch (Zero initial VRAM/RAM overhead)
        self.config.ui.translation_enabled = False

        # --- Initialize Offline Translator State (Lazy Loading on Demand) ---
        self._translator: Optional[OfflineTranslator] = None
        self._turn_accumulator: Optional[TurnAccumulator] = None
        self._is_loading_translation = False
        self._translation_available = is_translation_available()
        logger.info("Contextual translation configured for on-demand lazy loading.")

        # Debounced persistence of user-adjusted window size and position
        self._window_geometry_ready = False
        self._geometry_save_timer = QTimer(self)
        self._geometry_save_timer.setSingleShot(True)
        self._geometry_save_timer.setInterval(500)
        self._geometry_save_timer.timeout.connect(self._save_window_geometry_if_changed)

        self._setup_window_flags()
        self._setup_ui()

        # Companion minimalist RAM-only Notes window
        self.notes_window = NotesWindow(self.config)
        self.notes_window.dock_drag_delta_signal.connect(self._on_notes_dock_drag)
        self.notes_window.mode_change_requested_signal.connect(self._set_notes_mode)
        self.notes_window.hide_requested_signal.connect(self._hide_notes_window)
        self.notes_window.config_changed_signal.connect(self._on_notes_config_changed)

        self._apply_mode_layout()
        self._apply_styling()

        # Connect internal signals
        self.new_caption_signal.connect(self._on_new_caption)
        self.status_signal.connect(self._on_status_changed)
        self._translation_update_signal.connect(self._on_translation_panel_update)
        self._translation_reopened_signal.connect(self._on_translation_panel_reopened)
        self._translation_finalized_signal.connect(self._on_translation_panel_finalized)
        self._translation_loaded_signal.connect(self._on_translation_loaded)

    def _setup_window_flags(self):
        """Sets up window flags for non-intrusive floating overlay."""
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self.setMinimumSize(self.config.ui.min_width, self.config.ui.min_height)
        self._apply_window_geometry()

    def _apply_window_geometry(self):
        """Applies the active mode's saved window dimensions, position, and opacity safely."""
        target_w = max(self.config.ui.min_width, int(self.config.ui.default_width))
        target_h = max(self.config.ui.min_height, int(self.config.ui.default_height))

        saved_x = getattr(self.config.ui, "window_x", None)
        saved_y = getattr(self.config.ui, "window_y", None)

        if saved_x is not None and saved_y is not None:
            pos_x, pos_y = int(saved_x), int(saved_y)
            target_rect = QRect(pos_x, pos_y, target_w, target_h)
            matched_avail = None
            min_vis_w = min(100, target_w)
            min_vis_h = min(40, target_h)

            for scr in QApplication.screens():
                avail = scr.availableGeometry()
                inter = avail.intersected(target_rect)
                if inter.width() >= min_vis_w and inter.height() >= min_vis_h:
                    matched_avail = avail
                    break

            if matched_avail is not None:
                target_w = min(target_w, matched_avail.width())
                target_h = min(target_h, matched_avail.height())
                self.resize(target_w, target_h)
                self.move(pos_x, pos_y)
            else:
                primary = QApplication.primaryScreen()
                if primary is not None:
                    avail = primary.availableGeometry()
                    target_w = min(target_w, avail.width())
                    target_h = min(target_h, avail.height())
                    pos_x = max(avail.left(), min(pos_x, avail.right() - target_w + 1))
                    pos_y = max(avail.top(), min(pos_y, avail.bottom() - target_h + 1))
                self.resize(target_w, target_h)
                self.move(pos_x, pos_y)
        else:
            screen = QApplication.primaryScreen()
            if screen is not None:
                avail = screen.availableGeometry()
                target_w = min(target_w, avail.width())
                target_h = min(target_h, avail.height())
                self.resize(target_w, target_h)
                if getattr(self.config, "active_mode", None) == MODE_VIDEOS:
                    pos_x = avail.left() + max(0, (avail.width() - target_w) // 2)
                    pos_y = max(avail.top(), avail.bottom() - target_h - 48)
                    self.move(pos_x, pos_y)
            else:
                self.resize(target_w, target_h)

        self.setWindowOpacity(self.config.ui.window_opacity)

    def _mark_geometry_ready(self):
        self._window_geometry_ready = True

    def _setup_ui(self):
        """Constructs Dual-Pane and Single-Column layouts, headers, and controls."""
        self.container_frame = QFrame(self)
        self.container_frame.setObjectName("containerFrame")

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.addWidget(self.container_frame)

        self.frame_layout = QVBoxLayout(self.container_frame)
        self.frame_layout.setContentsMargins(10, 8, 10, 8)
        self.frame_layout.setSpacing(6)

        # --- Top Header / Drag Bar ---
        header_layout = QHBoxLayout()
        header_layout.setSpacing(4)

        self.title_label = QLabel("🩺 Captions", self)
        self.title_label.setObjectName("titleLabel")
        self.title_label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        header_layout.addWidget(self.title_label)

        # Hot Mode Switcher Pill (Interpretación ⇄ Videos)
        active_mode_meta = get_mode_meta(getattr(self.config, "active_mode", None))
        self.btn_mode = QPushButton(f"{active_mode_meta['icon']} {active_mode_meta['name']} ▾", self)
        self.btn_mode.setObjectName("btnMode")
        self.btn_mode.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_mode.setToolTip("Cambiar de modo (Interpretación ⇄ Videos) en caliente sin reiniciar Whisper")
        self.btn_mode.clicked.connect(self._show_mode_menu)
        header_layout.addWidget(self.btn_mode)

        self.status_badge = QLabel("⚪ Iniciando...", self)
        self.status_badge.setObjectName("statusBadge")
        self.status_badge.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        header_layout.addWidget(self.status_badge)

        header_layout.addStretch(1)

        # Engine Start/Stop Toggle Button
        self.btn_engine = QPushButton("⏹ Detener", self)
        self.btn_engine.setObjectName("btnEngine")
        self.btn_engine.setToolTip("Iniciar o Detener el motor de captura y transcripción")
        self.btn_engine.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_engine.clicked.connect(self._toggle_engine)
        header_layout.addWidget(self.btn_engine)

        # Font size controls (Original transcribed subtitles only)
        self.btn_font_minus = QPushButton("A-", self)
        self.btn_font_minus.setObjectName("btnFontMinus")
        self.btn_font_minus.setToolTip("Reducir tamaño de subtítulos originales")
        self.btn_font_minus.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_font_minus.clicked.connect(self._decrease_font_size)
        header_layout.addWidget(self.btn_font_minus)

        self.btn_font_plus = QPushButton("A+", self)
        self.btn_font_plus.setObjectName("btnFontPlus")
        self.btn_font_plus.setToolTip("Aumentar tamaño de subtítulos originales")
        self.btn_font_plus.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_font_plus.clicked.connect(self._increase_font_size)
        header_layout.addWidget(self.btn_font_plus)

        # Companion Notes Toggle Button (📝) — compact icon, right-click for placement menu
        self.btn_notes = QPushButton("📝", self)
        self.btn_notes.setObjectName("btnNotes")
        self.btn_notes.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_notes.setToolTip("Mostrar/Ocultar panel de notas (Clic derecho: posición)")
        self.btn_notes.clicked.connect(self._toggle_notes_window)
        self.btn_notes.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.btn_notes.customContextMenuRequested.connect(self._show_notes_menu)
        header_layout.addWidget(self.btn_notes)

        # Translation Toggle Button (🌐)
        self.btn_translation = QPushButton("🌐 Trad.", self)
        self.btn_translation.setObjectName("btnTranslation")
        self.btn_translation.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if self._translation_available:
            self.btn_translation.setToolTip("Activar/Desactivar traducción contextual offline (Carga bajo demanda)")
            self.btn_translation.clicked.connect(self._toggle_translation_panel)
        else:
            self.btn_translation.setToolTip("Instala argostranslate y los paquetes EN/ES para habilitar")
            self.btn_translation.setEnabled(False)
        header_layout.addWidget(self.btn_translation)

        # Opaque / Solid Background Toggle Button (⬛)
        is_opaque = getattr(self.config.ui, "opaque_mode", False)
        self.btn_opaque = QPushButton("⬛ Opaco ✓" if is_opaque else "⬛ Opaco", self)
        self.btn_opaque.setObjectName("btnOpaque")
        self.btn_opaque.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_opaque.setToolTip("Alternar entre modo 100% opaco (fondo sólido) y modo translúcido")
        self.btn_opaque.clicked.connect(self._toggle_opaque_mode)
        header_layout.addWidget(self.btn_opaque)

        # Themes Selector Button (🎨)
        current_theme_id = getattr(self.config.ui, "theme", "cyberpunk")
        current_theme = get_theme(current_theme_id)
        self.btn_theme = QPushButton(f"{current_theme['icon']} Tema", self)
        self.btn_theme.setObjectName("btnTheme")
        self.btn_theme.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_theme.setToolTip("Cambiar tema visual (Cyberpunk, Windows 98, Matrix, etc.)")
        self.btn_theme.clicked.connect(self._show_theme_menu)
        header_layout.addWidget(self.btn_theme)

        # Settings Button (⚙️)
        self.btn_settings = QPushButton("⚙️ Ajustes", self)
        self.btn_settings.setToolTip("Abrir panel de configuración")
        self.btn_settings.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_settings.clicked.connect(self._open_settings)
        header_layout.addWidget(self.btn_settings)

        # Close button - Force exits the application to release all VRAM
        self.btn_close = QPushButton("✕", self)
        self.btn_close.setToolTip("Cerrar aplicación y liberar VRAM de la GPU")
        self.btn_close.setObjectName("closeButton")
        self.btn_close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_close.clicked.connect(self._handle_close_app)
        header_layout.addWidget(self.btn_close)

        self.frame_layout.addLayout(header_layout)

        # --- Content Container ---
        # 1. Dual-Pane Columns Widget
        self.dual_pane_widget = QWidget(self)
        dual_layout = QHBoxLayout(self.dual_pane_widget)
        dual_layout.setContentsMargins(0, 0, 0, 0)
        dual_layout.setSpacing(10)

        # Left Column: English
        self.en_column_widget = QWidget(self)
        en_layout = QVBoxLayout(self.en_column_widget)
        en_layout.setContentsMargins(0, 0, 0, 0)
        en_layout.setSpacing(4)
        self.en_header_label = QLabel("🇺🇸 ENGLISH (Doctor / Provider)", self)
        self.en_header_label.setObjectName("enHeaderLabel")
        self.en_header_label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        en_layout.addWidget(self.en_header_label)

        self.text_display_en = CaptionDisplayEdit(self)
        self.text_display_en.setObjectName("captionDisplayEN")
        en_layout.addWidget(self.text_display_en, 1)
        dual_layout.addWidget(self.en_column_widget, 1)

        # Vertical Divider Bar
        self.divider_line = QFrame(self)
        self.divider_line.setFrameShape(QFrame.Shape.VLine)
        self.divider_line.setFrameShadow(QFrame.Shadow.Sunken)
        self.divider_line.setObjectName("verticalDivider")
        dual_layout.addWidget(self.divider_line)

        # Right Column: Spanish
        self.es_column_widget = QWidget(self)
        es_layout = QVBoxLayout(self.es_column_widget)
        es_layout.setContentsMargins(0, 0, 0, 0)
        es_layout.setSpacing(4)
        self.es_header_label = QLabel("🇪🇸 ESPAÑOL (Paciente)", self)
        self.es_header_label.setObjectName("esHeaderLabel")
        self.es_header_label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        es_layout.addWidget(self.es_header_label)

        self.text_display_es = CaptionDisplayEdit(self)
        self.text_display_es.setObjectName("captionDisplayES")
        es_layout.addWidget(self.text_display_es, 1)
        dual_layout.addWidget(self.es_column_widget, 1)

        self.frame_layout.addWidget(self.dual_pane_widget, 1)

        # 2. Single-Column Universal Widget
        self.single_pane_widget = QWidget(self)
        single_layout = QVBoxLayout(self.single_pane_widget)
        single_layout.setContentsMargins(0, 0, 0, 0)
        single_layout.setSpacing(4)

        self.text_display_single = CaptionDisplayEdit(self)
        self.text_display_single.setObjectName("captionDisplaySingle")
        single_layout.addWidget(self.text_display_single, 1)

        self.frame_layout.addWidget(self.single_pane_widget, 1)

        # --- 3. Translation Panel (Lower, Optional, Toggle-able) ---
        self._setup_translation_panel()

        # --- Bottom Status Bar & Action Controls ---
        bottom_layout = QHBoxLayout()
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(6)

        self.footer_info = QLabel("Arrastra desde la barra superior", self)
        self.footer_info.setObjectName("footerInfo")
        self.footer_info.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        bottom_layout.addWidget(self.footer_info)

        bottom_layout.addStretch(1)

        # Action Copy Buttons
        self.btn_copy_en = QPushButton("📋 Copiar EN", self)
        self.btn_copy_en.setToolTip("Copiar solo las intervenciones en inglés")
        self.btn_copy_en.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_copy_en.clicked.connect(self._copy_en_text)
        bottom_layout.addWidget(self.btn_copy_en)

        self.btn_copy_es = QPushButton("📋 Copiar ES", self)
        self.btn_copy_es.setToolTip("Copiar solo las intervenciones en español")
        self.btn_copy_es.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_copy_es.clicked.connect(self._copy_es_text)
        bottom_layout.addWidget(self.btn_copy_es)

        self.btn_copy_dialogue = QPushButton("📋 Copiar Diálogo", self)
        self.btn_copy_dialogue.setToolTip("Copiar todo el contenido al portapapeles")
        self.btn_copy_dialogue.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_copy_dialogue.clicked.connect(self._copy_dialogue_text)
        bottom_layout.addWidget(self.btn_copy_dialogue)

        # Clear button
        self.btn_clear = QPushButton("🗑️ Limpiar", self)
        self.btn_clear.setToolTip("Limpiar texto de la pantalla")
        self.btn_clear.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_clear.clicked.connect(self._clear_text)
        bottom_layout.addWidget(self.btn_clear)

        # Window Resize Grip
        self.size_grip = QSizeGrip(self)
        self.size_grip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.size_grip.setStyleSheet("width: 14px; height: 14px; background: transparent;")
        bottom_layout.addWidget(self.size_grip, 0, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight)

        self.frame_layout.addLayout(bottom_layout)

        # Initial placeholders
        self.text_display_en.append_caption("✨ Doctor captions will appear here...", self.config.ui.line_spacing)
        self.text_display_es.append_caption("✨ Los subtítulos del paciente aparecerán aquí...", self.config.ui.line_spacing)
        self.text_display_single.append_caption("✨ Subtítulos en tiempo real activados...", self.config.ui.line_spacing)

    def _setup_translation_panel(self):
        """Creates the lower translation panel with dual columns, initially hidden."""
        # Horizontal separator line
        self.translation_divider = QFrame(self)
        self.translation_divider.setFrameShape(QFrame.Shape.HLine)
        self.translation_divider.setFrameShadow(QFrame.Shadow.Sunken)
        self.translation_divider.setObjectName("translationDivider")
        self.frame_layout.addWidget(self.translation_divider)

        # Translation header
        trans_header_layout = QHBoxLayout()
        trans_header_layout.setContentsMargins(0, 0, 0, 0)
        trans_header_layout.setSpacing(6)
        self.translation_header_label = QLabel("🌐 Traducción Contextual (Offline / HIPAA)", self)
        self.translation_header_label.setObjectName("translationHeaderLabel")
        self.translation_header_label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        trans_header_layout.addWidget(self.translation_header_label)
        trans_header_layout.addStretch(1)

        self.translation_status_label = QLabel("", self)
        self.translation_status_label.setObjectName("translationStatusLabel")
        self.translation_status_label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        trans_header_layout.addWidget(self.translation_status_label)

        # Translation font size controls (A- / A+ for translated text)
        self.btn_trans_font_minus = QPushButton("A-", self)
        self.btn_trans_font_minus.setObjectName("btnTransFontMinus")
        self.btn_trans_font_minus.setToolTip("Reducir tamaño del texto traducido")
        self.btn_trans_font_minus.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_trans_font_minus.clicked.connect(self._decrease_trans_font_size)
        trans_header_layout.addWidget(self.btn_trans_font_minus)

        self.btn_trans_font_plus = QPushButton("A+", self)
        self.btn_trans_font_plus.setObjectName("btnTransFontPlus")
        self.btn_trans_font_plus.setToolTip("Aumentar tamaño del texto traducido")
        self.btn_trans_font_plus.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_trans_font_plus.clicked.connect(self._increase_trans_font_size)
        trans_header_layout.addWidget(self.btn_trans_font_plus)

        # Copy Translation Buttons (Separate ES and EN)
        self.btn_copy_trans_es = QPushButton("📋 Copiar Trad. ES", self)
        self.btn_copy_trans_es.setObjectName("btnCopyTransES")
        self.btn_copy_trans_es.setToolTip("Copiar todas las traducciones al español (Doctor ➔ Español)")
        self.btn_copy_trans_es.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_copy_trans_es.clicked.connect(self._copy_trans_es_text)
        trans_header_layout.addWidget(self.btn_copy_trans_es)

        self.btn_copy_trans_en = QPushButton("📋 Copiar Trad. EN", self)
        self.btn_copy_trans_en.setObjectName("btnCopyTransEN")
        self.btn_copy_trans_en.setToolTip("Copiar todas las traducciones al inglés (Paciente ➔ Inglés)")
        self.btn_copy_trans_en.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_copy_trans_en.clicked.connect(self._copy_trans_en_text)
        trans_header_layout.addWidget(self.btn_copy_trans_en)

        self.translation_header_widget = QWidget(self)
        self.translation_header_widget.setLayout(trans_header_layout)
        self.frame_layout.addWidget(self.translation_header_widget)

        # Dual-column translation content
        self.translation_panel_widget = QWidget(self)
        trans_panel_layout = QHBoxLayout(self.translation_panel_widget)
        trans_panel_layout.setContentsMargins(0, 0, 0, 0)
        trans_panel_layout.setSpacing(10)

        # Left: EN->ES translation (Doctor's words translated to Spanish)
        self.trans_en_column = QWidget(self)
        trans_en_layout = QVBoxLayout(self.trans_en_column)
        trans_en_layout.setContentsMargins(0, 0, 0, 0)
        trans_en_layout.setSpacing(2)
        self.trans_en_header = QLabel("🇺🇸→🇪🇸 Doctor (Traducido)", self)
        self.trans_en_header.setObjectName("transEnHeader")
        self.trans_en_header.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        trans_en_layout.addWidget(self.trans_en_header)

        self.trans_display_en = CaptionDisplayEdit(self)
        self.trans_display_en.setObjectName("transDisplayEN")
        self.trans_display_en.setPlaceholderText("✨ La traducción al español (Doctor) aparecerá aquí...")
        trans_en_layout.addWidget(self.trans_display_en, 1)
        trans_panel_layout.addWidget(self.trans_en_column, 1)

        # Vertical divider
        self.trans_divider_line = QFrame(self)
        self.trans_divider_line.setFrameShape(QFrame.Shape.VLine)
        self.trans_divider_line.setFrameShadow(QFrame.Shadow.Sunken)
        self.trans_divider_line.setObjectName("verticalDivider")
        trans_panel_layout.addWidget(self.trans_divider_line)

        # Right: ES->EN translation (Patient's words translated to English)
        self.trans_es_column = QWidget(self)
        trans_es_layout = QVBoxLayout(self.trans_es_column)
        trans_es_layout.setContentsMargins(0, 0, 0, 0)
        trans_es_layout.setSpacing(2)
        self.trans_es_header = QLabel("🇪🇸→🇺🇸 Paciente (Translated)", self)
        self.trans_es_header.setObjectName("transEsHeader")
        self.trans_es_header.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        trans_es_layout.addWidget(self.trans_es_header)

        self.trans_display_es = CaptionDisplayEdit(self)
        self.trans_display_es.setObjectName("transDisplayES")
        self.trans_display_es.setPlaceholderText("✨ English translation (Patient) will appear here...")
        trans_es_layout.addWidget(self.trans_display_es, 1)
        trans_panel_layout.addWidget(self.trans_es_column, 1)

        # Single-column translation (for Universal mode)
        self.trans_single_widget = QWidget(self)
        trans_single_layout = QVBoxLayout(self.trans_single_widget)
        trans_single_layout.setContentsMargins(0, 0, 0, 0)
        trans_single_layout.setSpacing(2)

        self.trans_display_single = CaptionDisplayEdit(self)
        self.trans_display_single.setObjectName("transDisplaySingle")
        self.trans_display_single.setPlaceholderText("✨ Traducciones en tiempo real aparecerán aquí...")
        trans_single_layout.addWidget(self.trans_display_single, 1)

        # Add both to a container so we can switch
        self.trans_content_widget = QWidget(self)
        trans_content_layout = QVBoxLayout(self.trans_content_widget)
        trans_content_layout.setContentsMargins(0, 0, 0, 0)
        trans_content_layout.setSpacing(0)
        trans_content_layout.addWidget(self.translation_panel_widget)
        trans_content_layout.addWidget(self.trans_single_widget)

        self.frame_layout.addWidget(self.trans_content_widget, 1)

        # Initial visibility: hidden unless translation_enabled is True in config
        translation_visible = self.config.ui.translation_enabled and self._translation_available
        self.translation_divider.setVisible(translation_visible)
        self.translation_header_widget.setVisible(translation_visible)
        self.trans_content_widget.setVisible(translation_visible)

    def _apply_mode_layout(self):
        """Shows or hides Dual-Pane vs Single-Column components based on view_mode."""
        is_split = (self.config.ui.view_mode == "split")
        self.dual_pane_widget.setVisible(is_split)
        self.single_pane_widget.setVisible(not is_split)

        self.btn_copy_en.setVisible(is_split)
        self.btn_copy_es.setVisible(is_split)

        # Translation panel sub-layout follows the same split/single mode
        translation_visible = self.config.ui.translation_enabled and self._translation_available
        if translation_visible:
            self.translation_panel_widget.setVisible(is_split)
            self.trans_single_widget.setVisible(not is_split)
        
        # Show/hide translation toggle button only in split mode (translation is language-pair based)
        # In single mode, translation still works but shows in a single column
        self.btn_translation.setVisible(self._translation_available)
        if self.config.ui.translation_enabled:
            self.btn_translation.setText("🌐 Trad. ✓")
        else:
            self.btn_translation.setText("🌐 Trad.")

        current_theme_id = getattr(self.config.ui, "theme", "cyberpunk")
        current_theme = get_theme(current_theme_id)
        is_win98 = current_theme.get("is_retro_win98", False)

        mode_meta = get_mode_meta(getattr(self.config, "active_mode", None))
        if hasattr(self, "btn_mode"):
            self.btn_mode.setText(f"{mode_meta['icon']} {mode_meta['name']} ▾")
            self.btn_mode.setToolTip(
                f"Modo actual: {mode_meta['name']} — Clic para cambiar de modo sin reiniciar Whisper"
            )

        if is_split:
            left_lang, right_lang = self._get_dual_langs()
            if (left_lang, right_lang) == ("en", "es"):
                self.en_header_label.setText("🇺🇸 ENGLISH (Doctor / Provider)")
                self.es_header_label.setText("🇪🇸 ESPAÑOL (Paciente)")
                self.btn_copy_en.setText("📋 Copiar EN")
                self.btn_copy_en.setToolTip("Copiar solo las intervenciones en inglés")
                self.btn_copy_es.setText("📋 Copiar ES")
                self.btn_copy_es.setToolTip("Copiar solo las intervenciones en español")
                self.trans_en_header.setText("🇺🇸→🇪🇸 Doctor (Traducido)")
                self.trans_es_header.setText("🇪🇸→🇺🇸 Paciente (Translated)")
                self.btn_copy_trans_es.setText("📋 Copiar Trad. ES")
                self.btn_copy_trans_es.setToolTip("Copiar todas las traducciones al español (Doctor ➔ Español)")
                self.btn_copy_trans_en.setText("📋 Copiar Trad. EN")
                self.btn_copy_trans_en.setToolTip("Copiar todas las traducciones al inglés (Paciente ➔ Inglés)")
            else:
                l_flag, l_name, l_short = get_language_info(left_lang)
                r_flag, r_name, r_short = get_language_info(right_lang)
                self.en_header_label.setText(f"{l_flag} {l_name.upper()} ({l_short})")
                self.es_header_label.setText(f"{r_flag} {r_name.upper()} ({r_short})")
                self.btn_copy_en.setText(f"📋 Copiar {l_short}")
                self.btn_copy_en.setToolTip(f"Copiar solo las intervenciones en {l_name}")
                self.btn_copy_es.setText(f"📋 Copiar {r_short}")
                self.btn_copy_es.setToolTip(f"Copiar solo las intervenciones en {r_name}")
                self.trans_en_header.setText(f"{l_flag}→{r_flag} {l_name} ({r_short})")
                self.trans_es_header.setText(f"{r_flag}→{l_flag} {r_name} ({l_short})")
                self.btn_copy_trans_es.setText(f"📋 Copiar Trad. {r_short}")
                self.btn_copy_trans_es.setToolTip(f"Copiar traducciones hacia {r_name}")
                self.btn_copy_trans_en.setText(f"📋 Copiar Trad. {l_short}")
                self.btn_copy_trans_en.setToolTip(f"Copiar traducciones hacia {l_name}")

            self.title_label.setText("💾 Captions 98" if is_win98 else f"{current_theme['icon']} Captions")
            self.btn_copy_dialogue.setText("📋 Copiar Diálogo")
        else:
            self.title_label.setText("💾 Captions 98" if is_win98 else f"{current_theme['icon']} Captions")
            self.btn_copy_dialogue.setText("📋 Copiar Todo")

        self.footer_info.setText(self._get_default_footer_text())

    def _get_default_footer_text(self) -> str:
        mode_meta = get_mode_meta(getattr(self.config, "active_mode", None))
        view_text = "Dual-Pane" if self.config.ui.view_mode == "split" else "Columna única"
        return f"Arrastra desde la barra superior | {mode_meta['icon']} {mode_meta['name']} · {view_text}"

    def _get_dual_langs(self) -> Tuple[str, str]:
        """Returns normalized (left_lang, right_lang) for 2-column mode."""
        left = normalize_lang_code(getattr(self.config.ui, "dual_left_lang", "en")) or "en"
        right = normalize_lang_code(getattr(self.config.ui, "dual_right_lang", "es")) or "es"
        if left == right:
            right = "es" if left != "es" else "en"
        return left, right

    def _apply_styling(self):
        """Applies dynamic theme stylesheet (including Windows 98, Matrix, Neon, etc.)."""
        font_size = self._current_font_size
        trans_font_size = self._current_trans_font_size
        theme_id = getattr(self.config.ui, "theme", "cyberpunk")
        current_theme = get_theme(theme_id)
        is_win98 = current_theme.get("is_retro_win98", False)

        is_opaque = getattr(self.config.ui, "opaque_mode", False) or is_win98
        if is_opaque:
            self.setWindowOpacity(1.0)
        else:
            self.setWindowOpacity(self.config.ui.window_opacity)

        if hasattr(self, 'btn_opaque'):
            self.btn_opaque.setText("⬛ Opaco ✓" if is_opaque else "⬛ Opaco")
        if hasattr(self, 'btn_theme'):
            self.btn_theme.setText(f"{current_theme['icon']} Tema")

        font_family = self.config.ui.font_family or current_theme["font_family"]
        qss = generate_theme_qss(
            theme_id=theme_id,
            font_size=font_size,
            trans_font_size=trans_font_size,
            line_spacing=self.config.ui.line_spacing,
            is_opaque=is_opaque,
            custom_font_family=font_family
        )
        self.setStyleSheet(qss)
        self._update_notes_button_state()
        if hasattr(self, "notes_window") and self.notes_window is not None:
            self.notes_window.apply_theme_from_config(self.config)

    # --- Hot Mode Switching (Interpretación ⇄ Videos) ---
    def _show_mode_menu(self):
        """Displays a popup menu allowing instant profile switching without reloading Whisper."""
        menu = QMenu(self)
        menu.setObjectName("modeMenu")
        active_mode = normalize_mode_id(getattr(self.config, "active_mode", None))

        for mode_id in MODE_ORDER:
            meta = get_mode_meta(mode_id)
            prof = self.config.get_profile(mode_id)
            if prof.view_mode == "split":
                l_short = get_language_info(prof.dual_left_lang)[2]
                r_short = get_language_info(prof.dual_right_lang)[2]
                hint = f"2 col · {l_short}/{r_short}"
            else:
                w_lang = normalize_lang_code(prof.whisper_language)
                lang_short = get_language_info(w_lang)[2] if w_lang else "Auto"
                hint = f"1 col · {lang_short}"
            action = menu.addAction(f"{meta['icon']} {meta['name']}  ({hint})")
            action.setCheckable(True)
            action.setChecked(mode_id == active_mode)
            action.triggered.connect(lambda checked, mid=mode_id: self.switch_mode(mid))

        menu.exec(self.btn_mode.mapToGlobal(QPoint(0, self.btn_mode.height() + 2)))

    def switch_mode(self, target_mode: str):
        """Hot-switches between 'Interpretación' and 'Videos' without restarting Whisper."""
        canonical = normalize_mode_id(target_mode)
        if not canonical or canonical == getattr(self.config, "active_mode", None):
            return

        # 1. Capture current geometry before leaving the current mode
        if self._geometry_save_timer.isActive():
            self._geometry_save_timer.stop()
        self._save_window_geometry_if_changed(save_to_disk=False)
        if hasattr(self, "notes_window") and self.notes_window is not None:
            self.notes_window.save_geometry_to_config()

        # 2. Prevent programmatic resize/move from overwriting the target mode's geometry
        self._window_geometry_ready = False

        # 3. Persist current mode snapshot & load target mode profile into live config
        self.config.switch_mode(canonical, save_current=True)
        self._current_font_size = self.config.ui.default_font_size
        self._current_trans_font_size = getattr(self.config.ui, "translation_font_size", 16)

        # 4. Apply target mode window geometry, layout, theme, and translator routing
        self._apply_window_geometry()
        if self._turn_accumulator:
            try:
                self._turn_accumulator.update_language_config(
                    pair_langs=self._get_dual_langs(),
                    single_target_lang=getattr(self.config.ui, "translation_target_lang", "es"),
                    view_mode=self.config.ui.view_mode,
                )
            except Exception:
                pass
        self._apply_mode_layout()
        self._apply_styling()
        self._sync_notes_visibility_and_geometry()

        # 5. Persist active_mode & notify EngineManager (updates Whisper language/task/prompt live)
        self.config.save_to_json()
        self.settings_changed_signal.emit(self.config)

        # 6. Re-enable geometry tracking after Qt settles the programmatic resize/move
        QTimer.singleShot(150, self._mark_geometry_ready)

        meta = get_mode_meta(canonical)
        self._flash_status_message(f"{meta['icon']} Modo cambiado a {meta['name']} (sin reiniciar Whisper)")

    # --- Theme Selection Menu & Switching ---
    def _show_theme_menu(self):
        """Displays a popup menu allowing instant visual theme selection."""
        menu = QMenu(self)
        menu.setObjectName("themeMenu")
        current_theme_id = getattr(self.config.ui, "theme", "cyberpunk")

        for key, th in THEMES.items():
            action = menu.addAction(f"{th['icon']} {th['name']}")
            action.setCheckable(True)
            action.setChecked(key == current_theme_id)
            action.triggered.connect(lambda checked, tid=key: self._set_theme(tid))

        menu.exec(self.btn_theme.mapToGlobal(QPoint(0, self.btn_theme.height() + 2)))

    def _set_theme(self, theme_id: str):
        """Switches the active theme, updates colors, and persists configuration."""
        theme = get_theme(theme_id)
        self.config.ui.theme = theme_id
        self.config.ui.font_family = theme["font_family"]
        self.config.ui.en_text_color = theme["en_color"]
        self.config.ui.es_text_color = theme["es_color"]
        self.config.ui.text_color = theme["single_color"]
        self.config.ui.secondary_text_color = theme["secondary_text_color"]
        self.config.ui.background_color = theme["background_color"]
        self.config.ui.border_color = theme["border_color"]

        if theme.get("is_retro_win98", False):
            self.config.ui.opaque_mode = True

        self._apply_mode_layout()
        self._apply_styling()
        self.config.save_to_json()
        self._flash_status_message(f"{theme['icon']} ¡Tema aplicado: {theme['name']}!")

    # --- Mouse Drag Events ---
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            child = self.childAt(event.position().toPoint())
            text_views = [
                self.text_display_en, self.text_display_en.viewport(),
                self.text_display_es, self.text_display_es.viewport(),
                self.text_display_single, self.text_display_single.viewport(),
                self.trans_display_en, self.trans_display_en.viewport(),
                self.trans_display_es, self.trans_display_es.viewport(),
                self.trans_display_single, self.trans_display_single.viewport(),
            ]
            if child not in text_views and not isinstance(child, QPushButton):
                self._is_dragging = True
                self._drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                event.accept()

    def mouseMoveEvent(self, event):
        if self._is_dragging and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._is_dragging = False

    # --- Companion Minimalist Notes Window Controls ---
    def _update_notes_button_state(self):
        if not hasattr(self, "btn_notes"):
            return
        enabled = bool(getattr(self.config.ui, "notes_enabled", True))
        self.btn_notes.setText("📝 ✓" if enabled else "📝")
        self.btn_notes.setProperty("active", "true" if enabled else "false")
        self.btn_notes.style().unpolish(self.btn_notes)
        self.btn_notes.style().polish(self.btn_notes)

    def _sync_notes_visibility_and_geometry(self):
        """Shows or hides NotesWindow according to config and aligns docked geometry."""
        self._update_notes_button_state()
        if not hasattr(self, "notes_window") or self.notes_window is None:
            return
        enabled = bool(getattr(self.config.ui, "notes_enabled", True))
        if enabled and self.isVisible() and not self.isMinimized():
            self.notes_window.apply_theme_from_config(self.config)
            self.notes_window.sync_to_anchor(self.geometry())
            if not self.notes_window.isVisible():
                self.notes_window.show()
        else:
            if self.notes_window.isVisible():
                self.notes_window.hide()

    def _toggle_notes_window(self):
        new_state = not bool(getattr(self.config.ui, "notes_enabled", True))
        self.config.ui.notes_enabled = new_state
        self._sync_notes_visibility_and_geometry()
        self.config.save_to_json()
        if new_state:
            self._flash_status_message("📝 Panel de notas activado (solo en memoria RAM)")
        else:
            self._flash_status_message("📝 Panel de notas oculto (el texto se mantiene mientras la app siga abierta)")

    def _hide_notes_window(self):
        self.config.ui.notes_enabled = False
        self._sync_notes_visibility_and_geometry()
        self.config.save_to_json()
        self._flash_status_message("📝 Panel de notas oculto")

    def _show_notes_menu(self, local_pos: QPoint):
        menu = QMenu(self)
        current_mode = normalize_notes_mode(getattr(self.config.ui, "notes_mode", NOTES_MODE_DOCK_LEFT))

        act_toggle = menu.addAction(
            "Ocultar notas" if getattr(self.config.ui, "notes_enabled", True) else "Mostrar notas"
        )
        act_toggle.triggered.connect(self._toggle_notes_window)
        menu.addSeparator()

        for mode_id, label in (
            (NOTES_MODE_DOCK_LEFT, "📌 Acoplar a la izquierda"),
            (NOTES_MODE_DOCK_RIGHT, "📌 Acoplar a la derecha"),
            (NOTES_MODE_FLOATING, "🪟 Ventana flotante"),
        ):
            act = menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(current_mode == mode_id)
            act.triggered.connect(lambda checked, m=mode_id: self._set_notes_mode(m))

        menu.exec(self.btn_notes.mapToGlobal(local_pos))

    def _set_notes_mode(self, new_mode: str):
        canonical = normalize_notes_mode(new_mode)
        old_mode = normalize_notes_mode(getattr(self.config.ui, "notes_mode", NOTES_MODE_DOCK_LEFT))
        if canonical == NOTES_MODE_FLOATING and old_mode != NOTES_MODE_FLOATING:
            if (
                getattr(self.config.ui, "notes_float_x", None) is None
                or getattr(self.config.ui, "notes_float_y", None) is None
            ) and hasattr(self, "notes_window") and self.notes_window.isVisible():
                geo = self.notes_window.geometry()
                self.config.ui.notes_float_x = geo.x()
                self.config.ui.notes_float_y = geo.y()
                self.config.ui.notes_float_width = max(180, geo.width())
                self.config.ui.notes_float_height = max(120, geo.height())

        self.config.ui.notes_mode = canonical
        self.config.ui.notes_enabled = True
        self._sync_notes_visibility_and_geometry()
        self.config.save_to_json()

        labels = {
            NOTES_MODE_DOCK_LEFT: "📌 Notas acopladas a la izquierda",
            NOTES_MODE_DOCK_RIGHT: "📌 Notas acopladas a la derecha",
            NOTES_MODE_FLOATING: "🪟 Notas en modo ventana flotante",
        }
        self._flash_status_message(labels.get(canonical, "📝 Modo de notas actualizado"))

    def _on_notes_dock_drag(self, dx: int, dy: int):
        """Moves the main overlay when dragging a docked NotesWindow so both move as one."""
        self.move(self.x() + dx, self.y() + dy)

    def _on_notes_config_changed(self):
        self.config.save_to_json()

    def showEvent(self, event):
        super().showEvent(event)
        self._window_geometry_ready = True
        self._sync_notes_visibility_and_geometry()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "notes_window") and self.notes_window is not None and self.notes_window.isVisible():
            mode = normalize_notes_mode(getattr(self.config.ui, "notes_mode", NOTES_MODE_DOCK_LEFT))
            if mode in (NOTES_MODE_DOCK_LEFT, NOTES_MODE_DOCK_RIGHT):
                self.notes_window.sync_to_anchor(self.geometry())
        if self._window_geometry_ready and self.isVisible() and not self.isMinimized():
            self._geometry_save_timer.start()

    def moveEvent(self, event):
        super().moveEvent(event)
        if hasattr(self, "notes_window") and self.notes_window is not None and self.notes_window.isVisible():
            mode = normalize_notes_mode(getattr(self.config.ui, "notes_mode", NOTES_MODE_DOCK_LEFT))
            if mode in (NOTES_MODE_DOCK_LEFT, NOTES_MODE_DOCK_RIGHT):
                self.notes_window.sync_to_anchor(self.geometry())
        if self._window_geometry_ready and self.isVisible() and not self.isMinimized():
            self._geometry_save_timer.start()

    def _save_window_geometry_if_changed(self, save_to_disk: bool = True):
        """Persists the user's current window dimensions and position into config/settings.json."""
        if self.isMinimized():
            return
        pos = self.pos()
        x, y = pos.x(), pos.y()
        w, h = self.width(), self.height()
        if w < self.config.ui.min_width or h < self.config.ui.min_height:
            return
        if (w, h, x, y) != (
            self.config.ui.default_width,
            self.config.ui.default_height,
            getattr(self.config.ui, "window_x", None),
            getattr(self.config.ui, "window_y", None),
        ):
            self.config.ui.default_width = w
            self.config.ui.default_height = h
            self.config.ui.window_x = x
            self.config.ui.window_y = y
            if save_to_disk:
                self.config.save_to_json()

    # --- Language-Aware Routing ---
    def _on_new_caption(self, text: str, duration_s: float, elapsed_s: float, language: str):
        if not self._is_engine_running or not text.strip():
            return

        clean_text = text.strip()
        left_lang, right_lang = self._get_dual_langs()
        is_whisper_translate = (getattr(self.config.whisper, "task", "transcribe") == "translate")
        lang_code = normalize_lang_code(language) or left_lang
        feed_lang = "en" if is_whisper_translate else lang_code

        if self.config.ui.view_mode == "single":
            self.text_display_single.append_caption(clean_text, self.config.ui.line_spacing)
            tag = (
                f"[{lang_code.upper()}→EN]"
                if (is_whisper_translate and lang_code != "en")
                else f"[{lang_code.upper()}]"
            )
            self._dialogue_history.append((tag, clean_text))
        else:
            if (left_lang, right_lang) == ("en", "es"):
                left_tag, right_tag = "🇺🇸 [Doctor]", "🇪🇸 [Paciente]"
            else:
                l_flag, l_name, _ = get_language_info(left_lang)
                r_flag, r_name, _ = get_language_info(right_lang)
                left_tag, right_tag = f"{l_flag} [{l_name}]", f"{r_flag} [{r_name}]"

            if lang_code == right_lang:
                self.text_display_es.append_caption(clean_text, self.config.ui.line_spacing)
                self._dialogue_history.append((right_tag, clean_text))
            else:
                self.text_display_en.append_caption(clean_text, self.config.ui.line_spacing)
                self._dialogue_history.append((left_tag, clean_text))

        # Feed the TurnAccumulator for contextual translation (runs in background thread)
        if self.config.ui.translation_enabled and self._turn_accumulator:
            try:
                self._turn_accumulator.push_chunk(clean_text, feed_lang)
            except Exception as e:
                logger.warning(f"Translation accumulator error (non-fatal): {e}")

    def _on_status_changed(self, status: str):
        status_map = {
            "loading_model": ("🟡 Cargando GPU...", "#FFD700"),
            "ready": ("🟢 Listo", "#00FF7F"),
            "listening": ("🟢 Escuchando", "#00FF7F"),
            "transcribing": ("⚡ Transcribiendo", "#FFE600"),
            "stopped": ("⏹ Detenido", "#FF6B6B"),
            "error": ("🔴 Error", "#FF4444")
        }
        text, color = status_map.get(status, (f"⚪ {status}", "#FFFFFF"))
        self.status_badge.setText(text)
        self.status_badge.setStyleSheet(
            f"color: {color}; font-size: 11px; padding: 2px 6px; "
            f"background-color: rgba(255, 255, 255, 0.08); border-radius: 4px;"
        )

    def _toggle_engine(self):
        self._is_engine_running = not self._is_engine_running
        if self._is_engine_running:
            self.btn_engine.setText("⏹ Detener")
            self._on_status_changed("listening")
            self.engine_toggle_requested_signal.emit(True)
        else:
            self.btn_engine.setText("▶ Iniciar")
            self._on_status_changed("stopped")
            self.engine_toggle_requested_signal.emit(False)

    def _open_settings(self):
        self._save_window_geometry_if_changed(save_to_disk=False)
        dlg = SettingsDialog(self.config, self)
        dlg.settings_saved_signal.connect(self._on_settings_saved)
        dlg.exec()

    def _on_settings_saved(self, new_config: AppConfig):
        self.config = new_config
        self._current_font_size = new_config.ui.default_font_size
        self._current_trans_font_size = getattr(new_config.ui, "translation_font_size", 16)
        self.setWindowOpacity(new_config.ui.window_opacity)
        if self._translator:
            try:
                self._translator.reload_translation_pairs()
            except Exception:
                pass
        if self._turn_accumulator:
            try:
                self._turn_accumulator.update_language_config(
                    pair_langs=self._get_dual_langs(),
                    single_target_lang=getattr(new_config.ui, "translation_target_lang", "es"),
                    view_mode=new_config.ui.view_mode,
                )
            except Exception:
                pass
        self._apply_mode_layout()
        self._apply_styling()
        self._sync_notes_visibility_and_geometry()
        self.settings_changed_signal.emit(new_config)

    def _increase_font_size(self):
        max_size = getattr(self.config.ui, "max_font_size", 42)
        if self._current_font_size < max_size:
            self._current_font_size += 2
            self.config.ui.default_font_size = self._current_font_size
            self._apply_styling()
            self.config.save_to_json()
            self._flash_status_message(f"🔍 Tamaño subtítulos originales: {self._current_font_size}px")

    def _decrease_font_size(self):
        min_size = getattr(self.config.ui, "min_font_size", 11)
        if self._current_font_size > min_size:
            self._current_font_size -= 2
            self.config.ui.default_font_size = self._current_font_size
            self._apply_styling()
            self.config.save_to_json()
            self._flash_status_message(f"🔍 Tamaño subtítulos originales: {self._current_font_size}px")

    def _increase_trans_font_size(self):
        max_size = getattr(self.config.ui, "max_font_size", 42)
        if self._current_trans_font_size < max_size:
            self._current_trans_font_size += 2
            self.config.ui.translation_font_size = self._current_trans_font_size
            self._apply_styling()
            self.config.save_to_json()
            self._flash_status_message(f"🔍 Tamaño texto traducido: {self._current_trans_font_size}px")

    def _decrease_trans_font_size(self):
        min_size = getattr(self.config.ui, "min_font_size", 11)
        if self._current_trans_font_size > min_size:
            self._current_trans_font_size -= 2
            self.config.ui.translation_font_size = self._current_trans_font_size
            self._apply_styling()
            self.config.save_to_json()
            self._flash_status_message(f"🔍 Tamaño texto traducido: {self._current_trans_font_size}px")

    def _copy_en_text(self):
        text = self.text_display_en.toPlainText().strip()
        if text:
            left_lang, _ = self._get_dual_langs()
            _, l_name, _ = get_language_info(left_lang)
            set_windows_clipboard_text(text)
            self._flash_status_message(f"✅ ¡Texto en {l_name} copiado!")

    def _copy_es_text(self):
        text = self.text_display_es.toPlainText().strip()
        if text:
            _, right_lang = self._get_dual_langs()
            _, r_name, _ = get_language_info(right_lang)
            set_windows_clipboard_text(text)
            self._flash_status_message(f"✅ ¡Texto en {r_name} copiado!")

    def _copy_dialogue_text(self):
        if self.config.ui.view_mode == "single":
            text = self.text_display_single.toPlainText().strip()
            if text:
                set_windows_clipboard_text(text)
                self._flash_status_message("✅ ¡Texto completo copiado!")
        else:
            if self._dialogue_history:
                formatted_dialogue = "\n\n".join(f"{tag}: {msg}" for tag, msg in self._dialogue_history)
                set_windows_clipboard_text(formatted_dialogue)
                self._flash_status_message("✅ ¡Diálogo completo ordenado copiado!")
            else:
                left_lang, right_lang = self._get_dual_langs()
                en = self.text_display_en.toPlainText().strip()
                es = self.text_display_es.toPlainText().strip()
                if (left_lang, right_lang) == ("en", "es"):
                    combined = f"--- DOCTOR (EN) ---\n{en}\n\n--- PACIENTE (ES) ---\n{es}"
                else:
                    _, l_name, l_short = get_language_info(left_lang)
                    _, r_name, r_short = get_language_info(right_lang)
                    combined = f"--- {l_name.upper()} ({l_short}) ---\n{en}\n\n--- {r_name.upper()} ({r_short}) ---\n{es}"
                set_windows_clipboard_text(combined)
                self._flash_status_message("✅ ¡Texto copiado!")

    def _flash_status_message(self, message: str):
        self.footer_info.setText(message)
        QTimer.singleShot(2500, lambda: self.footer_info.setText(self._get_default_footer_text()))

    def _copy_trans_es_text(self):
        """Copies all translations from the left-column speaker into the right-column language."""
        left_lang, right_lang = self._get_dual_langs()
        _, r_name, _ = get_language_info(right_lang)
        if self.config.ui.view_mode == "split":
            text = self.trans_display_en.toPlainText().strip()
        else:
            lines = [t for s, o, t in self._translation_history if normalize_lang_code(s) == left_lang and t]
            text = "\n\n".join(lines)
        if text:
            clean = re.sub(r'⏳\s*', '', text).strip()
            set_windows_clipboard_text(clean)
            self._flash_status_message(f"✅ ¡Traducciones al {r_name} copiadas!")
        else:
            self._flash_status_message(f"ℹ️ No hay traducciones al {r_name} para copiar.")

    def _copy_trans_en_text(self):
        """Copies all translations from the right-column speaker into the left-column language."""
        left_lang, right_lang = self._get_dual_langs()
        _, l_name, _ = get_language_info(left_lang)
        if self.config.ui.view_mode == "split":
            text = self.trans_display_es.toPlainText().strip()
        else:
            lines = [t for s, o, t in self._translation_history if normalize_lang_code(s) == right_lang and t]
            text = "\n\n".join(lines)
        if text:
            clean = re.sub(r'⏳\s*', '', text).strip()
            set_windows_clipboard_text(clean)
            self._flash_status_message(f"✅ ¡Traducciones al {l_name} copiadas!")
        else:
            self._flash_status_message(f"ℹ️ No hay traducciones al {l_name} para copiar.")

    def _clear_text(self):
        self.text_display_en.clear()
        self.text_display_es.clear()
        self.text_display_single.clear()
        self.trans_display_en.clear()
        self.trans_display_es.clear()
        self.trans_display_single.clear()
        self._dialogue_history.clear()
        self._translation_history.clear()
        if self._turn_accumulator:
            self._turn_accumulator.clear()
        self._flash_status_message("🗑️ Pantalla limpiada.")

    # --- Opaque / Solid Background Toggle ---
    def _toggle_opaque_mode(self):
        """Toggles between 100% solid opaque background and translucent floating overlay."""
        current = getattr(self.config.ui, "opaque_mode", False)
        self.config.ui.opaque_mode = not current
        if not self.config.ui.opaque_mode and self.config.ui.window_opacity >= 1.0:
            self.config.ui.window_opacity = 0.84
        self._apply_styling()
        self.config.save_to_json()
        if self.config.ui.opaque_mode:
            self.btn_opaque.setText("⬛ Opaco ✓")
            self._flash_status_message("⬛ Modo 100% Opaco activado (Fondo sólido sin transparencia)")
        else:
            self.btn_opaque.setText("⬛ Opaco")
            self._flash_status_message("🪟 Modo translúcido activado")

    # --- Translation Panel Toggle & Callbacks (Lazy Loading) ---
    def _toggle_translation_panel(self):
        """Toggles the contextual translation panel on or off with on-demand model loading."""
        if self._is_loading_translation:
            return  # Prevent clicks while loading in progress

        if not self.config.ui.translation_enabled:
            # Activate translation -> Asynchronously load models into memory
            self._activate_translation()
        else:
            # Deactivate translation -> Unload models and release memory
            self._deactivate_translation()

    def _activate_translation(self):
        """Starts asynchronous loading of translation models to avoid freezing the GUI."""
        self._is_loading_translation = True
        self.btn_translation.setEnabled(False)
        self.btn_translation.setText("⏳ Cargando...")
        self._flash_status_message("🌐 Cargando modelo de traducción Argos en memoria...")

        pair_langs = self._get_dual_langs()
        single_target = getattr(self.config.ui, "translation_target_lang", "es")
        view_mode = self.config.ui.view_mode

        def _loader_worker():
            try:
                translator = OfflineTranslator(load_immediately=True)
                if translator.is_ready:
                    translator.warmup()
                    turn_accumulator = TurnAccumulator(
                        translator=translator,
                        on_turn_updated=self._on_translation_updated_from_thread,
                        on_turn_finalized=self._on_translation_finalized_from_thread,
                        on_turn_reopened=self._on_translation_reopened_from_thread,
                        silence_timeout_s=2.8,
                        open_extension_s=3.2,
                        reopen_window_s=8.0,
                        pair_langs=pair_langs,
                        single_target_lang=single_target,
                        view_mode=view_mode,
                    )
                    self._pending_translator = translator
                    self._pending_accumulator = turn_accumulator
                    self._translation_loaded_signal.emit(True, "")
                else:
                    self._translation_loaded_signal.emit(
                        False, "Paquetes de idioma no encontrados. Descárgalos en Ajustes ➔ Audio y Motor."
                    )
            except Exception as e:
                logger.error(f"Error cargando traductor: {e}", exc_info=True)
                self._translation_loaded_signal.emit(False, str(e))

        threading.Thread(target=_loader_worker, daemon=True, name="TranslatorLoader").start()

    def _on_translation_loaded(self, success: bool, error_msg: str):
        """Callback on main Qt thread when model loading finishes."""
        self._is_loading_translation = False
        self.btn_translation.setEnabled(True)

        if success:
            self._translator = getattr(self, "_pending_translator", None)
            self._turn_accumulator = getattr(self, "_pending_accumulator", None)
            self.config.ui.translation_enabled = True

            # Make translation panels visible
            self.translation_divider.setVisible(True)
            self.translation_header_widget.setVisible(True)
            self.trans_content_widget.setVisible(True)

            is_split = (self.config.ui.view_mode == "split")
            self.translation_panel_widget.setVisible(is_split)
            self.trans_single_widget.setVisible(not is_split)

            self.btn_translation.setText("🌐 Trad. ✓")
            self._flash_status_message("🌐 Traducción contextual activada (Offline / HIPAA)")
            self.config.save_to_json()
        else:
            self.config.ui.translation_enabled = False
            self.btn_translation.setText("🌐 Trad.")
            err = error_msg if error_msg else "No se pudo cargar el modelo"
            self._flash_status_message(f"⚠️ {err}")

    def _deactivate_translation(self):
        """Hides translation panel and unloads models from memory."""
        self.config.ui.translation_enabled = False

        self.translation_divider.setVisible(False)
        self.translation_header_widget.setVisible(False)
        self.trans_content_widget.setVisible(False)

        self.btn_translation.setText("🌐 Trad.")

        if self._turn_accumulator:
            try:
                self._turn_accumulator.clear()
                self._turn_accumulator.shutdown()
            except Exception:
                pass
            self._turn_accumulator = None

        if self._translator:
            try:
                self._translator.unload()
            except Exception:
                pass
            self._translator = None

        # Clean memory / VRAM
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

        self._flash_status_message("🌐 Traducción desactivada (Recursos liberados)")
        self.config.save_to_json()

    def _on_translation_updated_from_thread(self, speaker: str, original: str, translated: str):
        """Thread-safe bridge: called from TurnAccumulator thread, emits Qt signal."""
        self._translation_update_signal.emit(speaker, original, translated)

    def _on_translation_reopened_from_thread(self, speaker: str, original: str, translated: str):
        """Thread-safe bridge: called when a recently sealed turn reopens after a pause."""
        self._translation_reopened_signal.emit(speaker, original, translated)

    def _on_translation_finalized_from_thread(self, speaker: str, original: str, translated: str):
        """Thread-safe bridge: called from TurnAccumulator thread, emits Qt signal."""
        self._translation_finalized_signal.emit(speaker, original, translated)

    def _format_single_trans_prefix(self, speaker: str) -> str:
        src = normalize_lang_code(speaker) or "en"
        tgt = normalize_lang_code(getattr(self.config.ui, "translation_target_lang", "es")) or "es"
        src_flag, _, _ = get_language_info(src)
        tgt_flag, _, _ = get_language_info(tgt)
        return f"{src_flag}→{tgt_flag}"

    def _on_translation_panel_reopened(self, speaker: str, original: str, translated: str):
        """Reopens the last finalized translation entry as a live draft when speech continues."""
        if not translated:
            return

        if self._translation_history and self._translation_history[-1][0] == speaker:
            self._translation_history.pop()

        if not self.config.ui.translation_enabled:
            return

        if self.config.ui.view_mode == "single":
            prefix = self._format_single_trans_prefix(speaker)
            self.trans_display_single.reopen_last_caption_as_draft(
                f"{prefix} {translated}", self.config.ui.line_spacing
            )
        else:
            left_lang, right_lang = self._get_dual_langs()
            spk_norm = normalize_lang_code(speaker)
            if spk_norm != right_lang:
                self.trans_display_en.reopen_last_caption_as_draft(
                    translated, self.config.ui.line_spacing
                )
                status = "⚡ Doctor continuando..." if (left_lang, right_lang) == ("en", "es") else f"⚡ {get_language_info(left_lang)[1]} continuando..."
                self.translation_status_label.setText(status)
            else:
                self.trans_display_es.reopen_last_caption_as_draft(
                    translated, self.config.ui.line_spacing
                )
                status = "⚡ Paciente continuando..." if (left_lang, right_lang) == ("en", "es") else f"⚡ {get_language_info(right_lang)[1]} continuando..."
                self.translation_status_label.setText(status)

    def _on_translation_panel_update(self, speaker: str, original: str, translated: str):
        """Updates the live translation display with the current working turn without erasing history."""
        if not self.config.ui.translation_enabled:
            return

        if self.config.ui.view_mode == "single":
            prefix = self._format_single_trans_prefix(speaker)
            self.trans_display_single.update_draft_caption(f"{prefix} {translated}", self.config.ui.line_spacing)
        else:
            left_lang, right_lang = self._get_dual_langs()
            spk_norm = normalize_lang_code(speaker)
            if spk_norm != right_lang:
                self.trans_display_en.update_draft_caption(translated, self.config.ui.line_spacing)
                status = "⚡ Doctor hablando..." if (left_lang, right_lang) == ("en", "es") else f"⚡ {get_language_info(left_lang)[1]} hablando..."
                self.translation_status_label.setText(status)
            else:
                self.trans_display_es.update_draft_caption(translated, self.config.ui.line_spacing)
                status = "⚡ Paciente hablando..." if (left_lang, right_lang) == ("en", "es") else f"⚡ {get_language_info(right_lang)[1]} hablando..."
                self.translation_status_label.setText(status)

    def _on_translation_panel_finalized(self, speaker: str, original: str, translated: str):
        """Appends the finalized (sealed) translation to the permanent history display."""
        if not translated:
            return

        self._translation_history.append((speaker, original, translated))
        self.translation_status_label.setText("")

        if not self.config.ui.translation_enabled:
            return

        if self.config.ui.view_mode == "single":
            prefix = self._format_single_trans_prefix(speaker)
            self.trans_display_single.commit_draft_caption(
                f"{prefix} {translated}", self.config.ui.line_spacing
            )
        else:
            _, right_lang = self._get_dual_langs()
            if normalize_lang_code(speaker) != right_lang:
                self.trans_display_en.commit_draft_caption(translated, self.config.ui.line_spacing)
            else:
                self.trans_display_es.commit_draft_caption(translated, self.config.ui.line_spacing)

    def _handle_close_app(self):
        """Forces immediate application exit and process termination to release GPU memory."""
        logger.info("Closing application via close button...")
        if self._geometry_save_timer.isActive():
            self._geometry_save_timer.stop()
        if hasattr(self, "notes_window") and self.notes_window is not None:
            self.notes_window.save_geometry_to_config()
            self.notes_window.clear_and_close()
        self._save_window_geometry_if_changed(save_to_disk=True)
        # Flush any pending translation turn
        if self._turn_accumulator:
            try:
                self._turn_accumulator.flush()
                self._turn_accumulator.shutdown()
            except Exception:
                pass
        if self._translator:
            try:
                self._translator.unload()
            except Exception:
                pass
        self.close()
        app = QApplication.instance()
        if app:
            app.quit()
        # Force terminate process to release CUDA VRAM instantly
        QTimer.singleShot(150, lambda: os._exit(0))

    def closeEvent(self, event: QCloseEvent):
        """Intercepts window close event to ensure process termination."""
        if self._geometry_save_timer.isActive():
            self._geometry_save_timer.stop()
        if hasattr(self, "notes_window") and self.notes_window is not None:
            self.notes_window.save_geometry_to_config()
            self.notes_window.clear_and_close()
        self._save_window_geometry_if_changed(save_to_disk=True)
        if self._turn_accumulator:
            try:
                self._turn_accumulator.flush()
                self._turn_accumulator.shutdown()
            except Exception:
                pass
        if self._translator:
            try:
                self._translator.unload()
            except Exception:
                pass
        event.accept()
        app = QApplication.instance()
        if app:
            app.quit()
        QTimer.singleShot(150, lambda: os._exit(0))
