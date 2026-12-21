"""
Minimalist RAM-only Companion Notes Window for Live Captions.
Features:
- Strictly RAM-only (HIPAA-compliant): note text is NEVER written to disk.
- Zero visual clutter: no title bar, no toolbar, only a thin top grip strip to drag.
- Two placement modes:
  * Docked ('dock_left' or 'dock_right'): flush next to the main overlay, matches height,
    and moves together with it as a single unit.
  * Floating ('floating'): independent movable/resizable window with saved geometry.
- Follows the active visual theme (including retro Windows 98).
- Plain text only with Ctrl+Wheel font zoom and right-click context menu.
"""
import logging
import time
from typing import Optional
from PyQt6.QtCore import Qt, QPoint, QRect, QEvent, QTimer, pyqtSignal
from PyQt6.QtGui import QKeySequence
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QFrame, QLabel,
    QPlainTextEdit, QSizeGrip, QMenu
)

try:
    import win32clipboard
except ImportError:
    win32clipboard = None

from config import (
    AppConfig,
    NOTES_MODE_DOCK_LEFT,
    NOTES_MODE_DOCK_RIGHT,
    NOTES_MODE_FLOATING,
    normalize_notes_mode,
)
from themes import get_theme, generate_notes_theme_qss

logger = logging.getLogger("NotesWindow")

NOTES_MIN_WIDTH = 180
NOTES_MAX_WIDTH = 800
NOTES_MIN_HEIGHT = 120
NOTES_MIN_FONT_SIZE = 9
NOTES_MAX_FONT_SIZE = 36
NOTES_EDGE_MARGIN = 10
DOCK_OVERLAP_PX = 8  # Compensates for 6px outer layout margins on both windows so borders sit flush


def _open_win32_clipboard_with_retry(retries: int = 5, delay_s: float = 0.015) -> bool:
    """Attempts to open the Windows clipboard, retrying briefly if another process holds it."""
    if win32clipboard is None:
        return False
    for attempt in range(retries):
        try:
            win32clipboard.OpenClipboard()
            return True
        except Exception as e:
            if attempt == retries - 1:
                logger.warning(f"Win32 OpenClipboard failed after {retries} attempts: {e}")
                return False
            time.sleep(delay_s)
    return False


def set_windows_clipboard_text(text: str) -> bool:
    """Writes plain text to the Windows clipboard via win32clipboard with PyQt6 fallback."""
    if text is None or text == "":
        return False

    normalized = text.replace("\u2029", "\n").replace("\r\n", "\n").replace("\r", "\n")
    qt_ok = False
    win_ok = False

    # 1. PyQt6 clipboard (uses '\n' internally)
    try:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(normalized)
            qt_ok = True
    except Exception as e:
        logger.warning(f"PyQt clipboard setText error: {e}")

    # 2. Native Win32 clipboard with CRLF line endings for Notepad/softphones/EHRs
    if win32clipboard is not None and _open_win32_clipboard_with_retry():
        try:
            win_text = normalized.replace("\n", "\r\n")
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(win_text, win32clipboard.CF_UNICODETEXT)
            win_ok = True
        except Exception as e:
            logger.warning(f"Win32 clipboard write error: {e}")
        finally:
            try:
                win32clipboard.CloseClipboard()
            except Exception:
                pass

    return win_ok or qt_ok


def get_windows_clipboard_text() -> str:
    """Reads plain text from the Windows clipboard via win32clipboard with PyQt6 fallback."""
    # 1. Native Win32 clipboard
    if win32clipboard is not None and _open_win32_clipboard_with_retry():
        raw_text = ""
        try:
            if win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_UNICODETEXT):
                data = win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT)
                if isinstance(data, str):
                    raw_text = data
            elif win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_TEXT):
                data = win32clipboard.GetClipboardData(win32clipboard.CF_TEXT)
                if isinstance(data, bytes):
                    try:
                        raw_text = data.decode("utf-8")
                    except UnicodeDecodeError:
                        raw_text = data.decode("mbcs", errors="replace")
                elif isinstance(data, str):
                    raw_text = data
        except Exception as e:
            logger.warning(f"Win32 clipboard read error: {e}")
        finally:
            try:
                win32clipboard.CloseClipboard()
            except Exception:
                pass

        if raw_text:
            return raw_text.rstrip("\x00").replace("\r\n", "\n").replace("\r", "\n")

    # 2. PyQt6 fallback
    try:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            text = clipboard.text()
            if text:
                return text.replace("\u2029", "\n").replace("\r\n", "\n").replace("\r", "\n")
    except Exception as e:
        logger.warning(f"PyQt clipboard read error: {e}")

    return ""


class NotesPlainTextEdit(QPlainTextEdit):
    """Minimalist plain-text editor with reliable Win32 clipboard support, Ctrl+Wheel zoom, and context menu."""
    font_size_changed = pyqtSignal(int)
    mode_change_requested = pyqtSignal(str)
    hide_requested = pyqtSignal()

    def __init__(self, get_mode_fn, get_font_size_fn, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._get_mode = get_mode_fn
        self._get_font_size = get_font_size_fn
        self.setObjectName("notesEditor")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setPlaceholderText("")
        self.setAcceptRichText(False) if hasattr(self, "setAcceptRichText") else None

    def copy(self):
        """Copies selected text directly to Windows clipboard (Win32 + PyQt fallback)."""
        cursor = self.textCursor()
        if cursor.hasSelection():
            clean_text = cursor.selectedText().replace("\u2029", "\n")
            set_windows_clipboard_text(clean_text)

    def cut(self):
        """Copies selected text to Windows clipboard and removes it if copy succeeded."""
        cursor = self.textCursor()
        if cursor.hasSelection():
            clean_text = cursor.selectedText().replace("\u2029", "\n")
            if set_windows_clipboard_text(clean_text):
                cursor.removeSelectedText()

    def paste(self):
        """Pastes plain text from Windows clipboard preserving undo history."""
        text = get_windows_clipboard_text()
        if text:
            self.insertPlainText(text)

    def keyPressEvent(self, event):
        mods = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        key = event.key()

        if event.matches(QKeySequence.StandardKey.Copy) or (
            mods == Qt.KeyboardModifier.ControlModifier and key == Qt.Key.Key_C
        ):
            self.copy()
            event.accept()
            return

        if event.matches(QKeySequence.StandardKey.Cut) or (
            mods == Qt.KeyboardModifier.ControlModifier and key == Qt.Key.Key_X
        ):
            self.cut()
            event.accept()
            return

        if event.matches(QKeySequence.StandardKey.Paste) or (
            mods == Qt.KeyboardModifier.ControlModifier and key == Qt.Key.Key_V
        ):
            self.paste()
            event.accept()
            return

        super().keyPressEvent(event)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta != 0:
                step = 1 if delta > 0 else -1
                current = int(self._get_font_size())
                new_size = max(NOTES_MIN_FONT_SIZE, min(NOTES_MAX_FONT_SIZE, current + step))
                if new_size != current:
                    self.font_size_changed.emit(new_size)
            event.accept()
            return
        super().wheelEvent(event)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        has_sel = self.textCursor().hasSelection()
        has_text = bool(self.toPlainText())
        has_clip = bool(get_windows_clipboard_text())

        act_undo = menu.addAction("Deshacer\tCtrl+Z")
        act_undo.setEnabled(self.document().isUndoAvailable())
        act_undo.triggered.connect(self.undo)

        act_redo = menu.addAction("Rehacer\tCtrl+Y")
        act_redo.setEnabled(self.document().isRedoAvailable())
        act_redo.triggered.connect(self.redo)

        menu.addSeparator()

        act_cut = menu.addAction("Cortar\tCtrl+X")
        act_cut.setEnabled(has_sel)
        act_cut.triggered.connect(self.cut)

        act_copy = menu.addAction("Copiar\tCtrl+C")
        act_copy.setEnabled(has_sel)
        act_copy.triggered.connect(self.copy)

        act_paste = menu.addAction("Pegar\tCtrl+V")
        act_paste.setEnabled(has_clip)
        act_paste.triggered.connect(self.paste)

        act_select_all = menu.addAction("Seleccionar todo\tCtrl+A")
        act_select_all.setEnabled(has_text)
        act_select_all.triggered.connect(self.selectAll)

        menu.addSeparator()
        _append_notes_actions(
            menu=menu,
            current_mode=self._get_mode(),
            on_mode=self.mode_change_requested.emit,
            on_clear=self.clear,
            on_hide=self.hide_requested.emit,
        )
        menu.exec(event.globalPos())


def _append_notes_actions(menu: QMenu, current_mode: str, on_mode, on_clear, on_hide):
    """Appends discreet Notes placement and lifecycle actions to a context menu."""
    mode = normalize_notes_mode(current_mode)

    act_left = menu.addAction("📌 Acoplar a la izquierda")
    act_left.setCheckable(True)
    act_left.setChecked(mode == NOTES_MODE_DOCK_LEFT)
    act_left.triggered.connect(lambda: on_mode(NOTES_MODE_DOCK_LEFT))

    act_right = menu.addAction("📌 Acoplar a la derecha")
    act_right.setCheckable(True)
    act_right.setChecked(mode == NOTES_MODE_DOCK_RIGHT)
    act_right.triggered.connect(lambda: on_mode(NOTES_MODE_DOCK_RIGHT))

    act_float = menu.addAction("🪟 Ventana flotante")
    act_float.setCheckable(True)
    act_float.setChecked(mode == NOTES_MODE_FLOATING)
    act_float.triggered.connect(lambda: on_mode(NOTES_MODE_FLOATING))

    menu.addSeparator()

    act_clear = menu.addAction("🗑️ Limpiar notas")
    act_clear.triggered.connect(on_clear)

    act_hide = menu.addAction("✕ Ocultar notas")
    act_hide.triggered.connect(on_hide)


class NotesWindow(QWidget):
    """
    Minimalist always-on-top companion scratchpad window.
    Note text exists solely in memory and is cleared on application exit.
    """
    dock_drag_delta_signal = pyqtSignal(int, int)
    mode_change_requested_signal = pyqtSignal(str)
    hide_requested_signal = pyqtSignal()
    config_changed_signal = pyqtSignal()

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.config = config
        self._last_anchor_rect: Optional[QRect] = None
        self._is_syncing_geometry = False

        # Drag / resize state
        self._is_dragging = False
        self._drag_last_global = QPoint()
        self._drag_offset = QPoint()
        self._is_edge_resizing = False
        self._resize_edge: Optional[str] = None  # "left" or "right"
        self._resize_start_global_x = 0
        self._resize_start_width = 360

        # Debounced persistence for floating geometry changes
        self._float_save_timer = QTimer(self)
        self._float_save_timer.setSingleShot(True)
        self._float_save_timer.setInterval(400)
        self._float_save_timer.timeout.connect(self._on_float_save_timeout)

        # Frameless, always-on-top, tool window — intentionally WITHOUT WA_ShowWithoutActivating
        # so clicking inside the editor focuses it immediately for typing.
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(NOTES_MIN_WIDTH, NOTES_MIN_HEIGHT)
        self.setMouseTracking(True)

        self._setup_ui()
        self.apply_theme_from_config(self.config)

    def _setup_ui(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(6, 6, 6, 6)
        outer_layout.setSpacing(0)

        self.container_frame = QFrame(self)
        self.container_frame.setObjectName("notesContainerFrame")
        self.container_frame.setMouseTracking(True)
        outer_layout.addWidget(self.container_frame)

        frame_layout = QVBoxLayout(self.container_frame)
        frame_layout.setContentsMargins(6, 3, 6, 6)
        frame_layout.setSpacing(2)

        # Thin, unobtrusive top drag strip (no title text, no toolbar)
        self.drag_handle = QFrame(self.container_frame)
        self.drag_handle.setObjectName("notesDragHandle")
        self.drag_handle.setFixedHeight(12)
        self.drag_handle.setCursor(Qt.CursorShape.SizeAllCursor)
        self.drag_handle.setToolTip("Arrastra para mover · Clic derecho para opciones")

        handle_layout = QVBoxLayout(self.drag_handle)
        handle_layout.setContentsMargins(0, 0, 0, 0)
        handle_layout.setSpacing(0)

        self.grip_dots = QLabel("⋯", self.drag_handle)
        self.grip_dots.setObjectName("notesGripDots")
        self.grip_dots.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.grip_dots.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        handle_layout.addWidget(self.grip_dots)

        frame_layout.addWidget(self.drag_handle)

        # Pure plain-text editor occupying the rest of the window
        self.editor = NotesPlainTextEdit(
            get_mode_fn=lambda: normalize_notes_mode(getattr(self.config.ui, "notes_mode", NOTES_MODE_DOCK_LEFT)),
            get_font_size_fn=lambda: int(getattr(self.config.ui, "notes_font_size", 13)),
            parent=self.container_frame,
        )
        self.editor.font_size_changed.connect(self._on_font_size_changed)
        self.editor.mode_change_requested.connect(self.mode_change_requested_signal.emit)
        self.editor.hide_requested.connect(self.hide_requested_signal.emit)
        frame_layout.addWidget(self.editor, 1)

        # Floating bottom-right resize grip (visible only in floating mode — 0px footer overhead)
        self.size_grip = QSizeGrip(self.container_frame)
        self.size_grip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.size_grip.setStyleSheet("width: 14px; height: 14px; background: transparent;")
        self._update_size_grip_position()
        self.size_grip.setVisible(self._get_notes_mode() == NOTES_MODE_FLOATING)

        # Install event filters only after all child widgets exist
        self.container_frame.installEventFilter(self)
        self.drag_handle.installEventFilter(self)

    def _get_notes_mode(self) -> str:
        return normalize_notes_mode(getattr(self.config.ui, "notes_mode", NOTES_MODE_DOCK_LEFT))

    def _update_size_grip_position(self):
        if not hasattr(self, "size_grip") or not hasattr(self, "container_frame"):
            return
        grip_size = 14
        x = max(0, self.container_frame.width() - grip_size - 2)
        y = max(0, self.container_frame.height() - grip_size - 2)
        self.size_grip.setGeometry(x, y, grip_size, grip_size)
        self.size_grip.raise_()

    def _on_font_size_changed(self, new_size: int):
        self.config.ui.notes_font_size = int(new_size)
        self.apply_theme_from_config(self.config)
        self.config_changed_signal.emit()

    def _open_notes_menu(self, global_pos: QPoint):
        menu = QMenu(self)
        _append_notes_actions(
            menu=menu,
            current_mode=self._get_notes_mode(),
            on_mode=self.mode_change_requested_signal.emit,
            on_clear=self.editor.clear,
            on_hide=self.hide_requested_signal.emit,
        )
        menu.exec(global_pos)

    def _hit_test_dock_edge(self, pos_in_self: QPoint) -> Optional[str]:
        """Returns 'left' or 'right' if hovering the resizable outer edge in docked mode."""
        mode = self._get_notes_mode()
        if mode == NOTES_MODE_DOCK_LEFT and pos_in_self.x() <= (6 + NOTES_EDGE_MARGIN):
            return "left"
        if mode == NOTES_MODE_DOCK_RIGHT and pos_in_self.x() >= (self.width() - 6 - NOTES_EDGE_MARGIN):
            return "right"
        return None

    def _start_drag(self, global_pos: QPoint):
        self._is_dragging = True
        self._drag_last_global = global_pos
        self._drag_offset = global_pos - self.frameGeometry().topLeft()

    def _continue_drag(self, global_pos: QPoint):
        mode = self._get_notes_mode()
        if mode in (NOTES_MODE_DOCK_LEFT, NOTES_MODE_DOCK_RIGHT):
            dx = global_pos.x() - self._drag_last_global.x()
            dy = global_pos.y() - self._drag_last_global.y()
            if dx != 0 or dy != 0:
                self._drag_last_global = global_pos
                self.dock_drag_delta_signal.emit(dx, dy)
        else:
            self.move(global_pos - self._drag_offset)

    def _finish_drag(self):
        if self._is_dragging:
            self._is_dragging = False
            if self._get_notes_mode() == NOTES_MODE_FLOATING:
                self.save_geometry_to_config()
                self.config_changed_signal.emit()

    def _start_edge_resize(self, edge: str, global_x: int):
        self._is_edge_resizing = True
        self._resize_edge = edge
        self._resize_start_global_x = global_x
        self._resize_start_width = self.width()

    def _continue_edge_resize(self, global_x: int):
        dx = global_x - self._resize_start_global_x
        if self._resize_edge == "left":
            new_w = self._resize_start_width - dx
        else:
            new_w = self._resize_start_width + dx
        new_w = max(NOTES_MIN_WIDTH, min(NOTES_MAX_WIDTH, int(new_w)))
        if new_w != int(getattr(self.config.ui, "notes_width", 360)):
            self.config.ui.notes_width = new_w
            if self._last_anchor_rect is not None:
                self.sync_to_anchor(self._last_anchor_rect)

    def _finish_edge_resize(self):
        if self._is_edge_resizing:
            self._is_edge_resizing = False
            self._resize_edge = None
            self.save_geometry_to_config()
            self.config_changed_signal.emit()

    def eventFilter(self, obj, event):
        etype = event.type()
        drag_handle = getattr(self, "drag_handle", None)
        container_frame = getattr(self, "container_frame", None)

        if drag_handle is not None and obj is drag_handle:
            if etype == QEvent.Type.MouseButtonPress:
                if event.button() == Qt.MouseButton.LeftButton:
                    self._start_drag(event.globalPosition().toPoint())
                    return True
                if event.button() == Qt.MouseButton.RightButton:
                    self._open_notes_menu(event.globalPosition().toPoint())
                    return True
            elif etype == QEvent.Type.MouseMove and self._is_dragging:
                if event.buttons() & Qt.MouseButton.LeftButton:
                    self._continue_drag(event.globalPosition().toPoint())
                    return True
            elif etype == QEvent.Type.MouseButtonRelease and self._is_dragging:
                self._finish_drag()
                return True

        elif container_frame is not None and obj is container_frame:
            if etype == QEvent.Type.MouseMove:
                pos_self = self.container_frame.mapTo(self, event.position().toPoint())
                if self._is_edge_resizing:
                    self._continue_edge_resize(event.globalPosition().toPoint().x())
                    return True
                if self._is_dragging:
                    self._continue_drag(event.globalPosition().toPoint())
                    return True
                edge = self._hit_test_dock_edge(pos_self)
                if edge is not None:
                    self.container_frame.setCursor(Qt.CursorShape.SizeHorCursor)
                else:
                    self.container_frame.unsetCursor()
            elif etype == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                pos_self = self.container_frame.mapTo(self, event.position().toPoint())
                edge = self._hit_test_dock_edge(pos_self)
                if edge is not None:
                    self._start_edge_resize(edge, event.globalPosition().toPoint().x())
                    return True
            elif etype == QEvent.Type.MouseButtonRelease:
                if self._is_edge_resizing:
                    self._finish_edge_resize()
                    return True
                if self._is_dragging:
                    self._finish_drag()
                    return True

        return super().eventFilter(obj, event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            edge = self._hit_test_dock_edge(pos)
            if edge is not None:
                self._start_edge_resize(edge, event.globalPosition().toPoint().x())
                event.accept()
                return
            self._start_drag(event.globalPosition().toPoint())
            event.accept()
            return
        if event.button() == Qt.MouseButton.RightButton:
            self._open_notes_menu(event.globalPosition().toPoint())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_edge_resizing and (event.buttons() & Qt.MouseButton.LeftButton):
            self._continue_edge_resize(event.globalPosition().toPoint().x())
            event.accept()
            return
        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            self._continue_drag(event.globalPosition().toPoint())
            event.accept()
            return
        edge = self._hit_test_dock_edge(event.position().toPoint())
        if edge is not None:
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._is_edge_resizing:
            self._finish_edge_resize()
            event.accept()
            return
        if self._is_dragging:
            self._finish_drag()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_size_grip_position()
        if (
            not self._is_syncing_geometry
            and self.isVisible()
            and self._get_notes_mode() == NOTES_MODE_FLOATING
        ):
            self._float_save_timer.start()

    def moveEvent(self, event):
        super().moveEvent(event)
        if (
            not self._is_syncing_geometry
            and self.isVisible()
            and self._get_notes_mode() == NOTES_MODE_FLOATING
        ):
            self._float_save_timer.start()

    def _on_float_save_timeout(self):
        if self._get_notes_mode() == NOTES_MODE_FLOATING:
            self.save_geometry_to_config()
            self.config_changed_signal.emit()

    def apply_theme_from_config(self, config: AppConfig):
        """Updates stylesheet and opacity to match the main overlay's active theme."""
        self.config = config
        theme_id = getattr(config.ui, "theme", "cyberpunk")
        current_theme = get_theme(theme_id)
        is_win98 = current_theme.get("is_retro_win98", False)
        is_opaque = getattr(config.ui, "opaque_mode", False) or is_win98
        font_family = config.ui.font_family or current_theme["font_family"]
        font_size = max(
            NOTES_MIN_FONT_SIZE,
            min(NOTES_MAX_FONT_SIZE, int(getattr(config.ui, "notes_font_size", 13))),
        )

        self.setWindowOpacity(1.0 if is_opaque else float(config.ui.window_opacity))
        qss = generate_notes_theme_qss(
            theme_id=theme_id,
            font_size=font_size,
            is_opaque=is_opaque,
            custom_font_family=font_family,
        )
        self.setStyleSheet(qss)

    def sync_to_anchor(self, anchor_rect: QRect):
        """
        Positions and sizes the NotesWindow relative to the main overlay (docked mode)
        or restores its independent geometry (floating mode).
        """
        self._last_anchor_rect = QRect(anchor_rect)
        mode = self._get_notes_mode()
        self.size_grip.setVisible(mode == NOTES_MODE_FLOATING)

        screens = QApplication.screens()
        primary = QApplication.primaryScreen()
        vgeo = primary.virtualGeometry() if primary is not None else QRect(0, 0, 1920, 1080)

        self._is_syncing_geometry = True
        try:
            if mode == NOTES_MODE_DOCK_LEFT:
                w = max(NOTES_MIN_WIDTH, min(NOTES_MAX_WIDTH, int(getattr(self.config.ui, "notes_width", 360))))
                h = max(NOTES_MIN_HEIGHT, anchor_rect.height())
                x = anchor_rect.x() - w + DOCK_OVERLAP_PX
                y = anchor_rect.y()
                if x < vgeo.left():
                    x = vgeo.left()
                self.resize(w, h)
                self.move(x, y)

            elif mode == NOTES_MODE_DOCK_RIGHT:
                w = max(NOTES_MIN_WIDTH, min(NOTES_MAX_WIDTH, int(getattr(self.config.ui, "notes_width", 360))))
                h = max(NOTES_MIN_HEIGHT, anchor_rect.height())
                x = anchor_rect.x() + anchor_rect.width() - DOCK_OVERLAP_PX
                y = anchor_rect.y()
                if x + w > vgeo.right() + 1:
                    x = max(vgeo.left(), vgeo.right() - w + 1)
                self.resize(w, h)
                self.move(x, y)

            else:  # NOTES_MODE_FLOATING
                target_w = max(NOTES_MIN_WIDTH, int(getattr(self.config.ui, "notes_float_width", 380)))
                target_h = max(NOTES_MIN_HEIGHT, int(getattr(self.config.ui, "notes_float_height", 280)))
                saved_x = getattr(self.config.ui, "notes_float_x", None)
                saved_y = getattr(self.config.ui, "notes_float_y", None)

                if saved_x is not None and saved_y is not None:
                    pos_x, pos_y = int(saved_x), int(saved_y)
                    target_rect = QRect(pos_x, pos_y, target_w, target_h)
                    matched_avail = None
                    min_vis_w = min(100, target_w)
                    min_vis_h = min(40, target_h)
                    for scr in screens:
                        avail = scr.availableGeometry()
                        inter = avail.intersected(target_rect)
                        if inter.width() >= min_vis_w and inter.height() >= min_vis_h:
                            matched_avail = avail
                            break
                    if matched_avail is not None:
                        target_w = min(target_w, matched_avail.width())
                        target_h = min(target_h, matched_avail.height())
                    elif primary is not None:
                        avail = primary.availableGeometry()
                        target_w = min(target_w, avail.width())
                        target_h = min(target_h, avail.height())
                        pos_x = max(avail.left(), min(pos_x, avail.right() - target_w + 1))
                        pos_y = max(avail.top(), min(pos_y, avail.bottom() - target_h + 1))
                else:
                    # First-time floating placement: gently to the left of main overlay
                    pos_x = anchor_rect.x() - target_w - 8
                    pos_y = anchor_rect.y()
                    if primary is not None:
                        avail = primary.availableGeometry()
                        target_w = min(target_w, avail.width())
                        target_h = min(target_h, avail.height())
                        pos_x = max(avail.left(), min(pos_x, avail.right() - target_w + 1))
                        pos_y = max(avail.top(), min(pos_y, avail.bottom() - target_h + 1))

                self.resize(target_w, target_h)
                self.move(pos_x, pos_y)
        finally:
            self._is_syncing_geometry = False

    def save_geometry_to_config(self):
        """Stores current window geometry (not text!) into the live UIConfig."""
        mode = self._get_notes_mode()
        if mode == NOTES_MODE_FLOATING:
            pos = self.pos()
            w = max(NOTES_MIN_WIDTH, int(self.width()))
            h = max(NOTES_MIN_HEIGHT, int(self.height()))
            self.config.ui.notes_float_width = w
            self.config.ui.notes_float_height = h
            self.config.ui.notes_float_x = int(pos.x())
            self.config.ui.notes_float_y = int(pos.y())
        else:
            w = max(NOTES_MIN_WIDTH, min(NOTES_MAX_WIDTH, int(self.width())))
            self.config.ui.notes_width = w

    def clear_and_close(self):
        """Wipes RAM-only notes and closes the companion window."""
        if self._float_save_timer.isActive():
            self._float_save_timer.stop()
        self.editor.clear()
        self.close()
