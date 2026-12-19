"""
Visual Themes Module for Real-Time Medical Live Captions & Universal Subtitling.
Provides distinctive palettes and authentic styling, including a full-featured Windows 98 Retro aesthetic.
"""
from typing import Dict, Any


THEMES: Dict[str, Dict[str, Any]] = {
    "cyberpunk": {
        "id": "cyberpunk",
        "name": "Cyberpunk Neón",
        "icon": "⚡",
        "description": "Estilo moderno oscuro con acentos Cyan Eléctrico y Amarillo Neón.",
        "en_color": "#00E5FF",
        "es_color": "#FFE600",
        "single_color": "#FFE600",
        "text_color": "#FFE600",
        "secondary_text_color": "#A0A0A0",
        "background_color": "rgba(16, 18, 22, 0.85)",
        "bg_opaque": "#0B0D13",
        "border_color": "rgba(255, 230, 0, 0.35)",
        "font_family": "Segoe UI",
        "is_retro_win98": False,
    },
    "win98": {
        "id": "win98",
        "name": "Windows 98 Clásico",
        "icon": "💾",
        "description": "Estética nostálgica de los 90s: gris clásico, biseles 3D y azul marino.",
        "en_color": "#000080",      # Azul Marino clásico Win98
        "es_color": "#800000",      # Carmesí clásico
        "single_color": "#000000",
        "text_color": "#000000",    # Negro estándar de texto
        "secondary_text_color": "#333333",
        "background_color": "#C0C0C0",
        "bg_opaque": "#C0C0C0",
        "border_color": "#808080",
        "font_family": "Tahoma",
        "is_retro_win98": True,
    },
    "matrix": {
        "id": "matrix",
        "name": "Matrix Hacker",
        "icon": "📟",
        "description": "Terminal hacker en negro absoluto con texto verde fósforo CRT.",
        "en_color": "#00FF66",
        "es_color": "#33FF33",
        "single_color": "#00FF66",
        "text_color": "#00FF66",
        "secondary_text_color": "#00AA44",
        "background_color": "rgba(4, 10, 4, 0.88)",
        "bg_opaque": "#030803",
        "border_color": "rgba(0, 255, 102, 0.40)",
        "font_family": "Consolas",
        "is_retro_win98": False,
    },
    "midnight": {
        "id": "midnight",
        "name": "Midnight Navy",
        "icon": "🌌",
        "description": "Azul noche profundo elegante con acentos en azul cielo y oro cálido.",
        "en_color": "#70D6FF",
        "es_color": "#FFD166",
        "single_color": "#70D6FF",
        "text_color": "#70D6FF",
        "secondary_text_color": "#8D99AE",
        "background_color": "rgba(10, 17, 40, 0.88)",
        "bg_opaque": "#070D1E",
        "border_color": "rgba(112, 214, 255, 0.35)",
        "font_family": "Segoe UI",
        "is_retro_win98": False,
    },
    "dracula": {
        "id": "dracula",
        "name": "Dracula Synthwave",
        "icon": "🔮",
        "description": "Púrpura espacial con acentos en menta pastel y rosa neón.",
        "en_color": "#80FFEA",
        "es_color": "#FF79C6",
        "single_color": "#BD93F9",
        "text_color": "#BD93F9",
        "secondary_text_color": "#6272A4",
        "background_color": "rgba(24, 18, 43, 0.88)",
        "bg_opaque": "#140F24",
        "border_color": "rgba(255, 121, 198, 0.35)",
        "font_family": "Segoe UI",
        "is_retro_win98": False,
    },
    "light": {
        "id": "light",
        "name": "Papel / Alto Contraste",
        "icon": "☀️",
        "description": "Fondo blanco perla de alta visibilidad para entornos iluminados.",
        "en_color": "#0047AB",
        "es_color": "#900C3F",
        "single_color": "#111111",
        "text_color": "#111111",
        "secondary_text_color": "#555555",
        "background_color": "rgba(248, 249, 250, 0.92)",
        "bg_opaque": "#F0F2F5",
        "border_color": "rgba(0, 71, 171, 0.30)",
        "font_family": "Segoe UI",
        "is_retro_win98": False,
    }
}


def get_theme(theme_id: str) -> Dict[str, Any]:
    """Returns the theme dictionary for the specified id, falling back to 'cyberpunk'."""
    return THEMES.get(theme_id, THEMES["cyberpunk"])


def generate_theme_qss(
    theme_id: str,
    font_size: int,
    trans_font_size: int,
    line_spacing: float,
    is_opaque: bool,
    custom_font_family: str = None
) -> str:
    """
    Generates dynamic Qt StyleSheet (QSS) tailoring every widget to the selected theme.
    Handles the special retro 3D beveled aesthetics of Windows 98 as well as modern glassmorphic themes.
    """
    theme = get_theme(theme_id)
    is_win98 = theme.get("is_retro_win98", False)

    font_family = custom_font_family or theme.get("font_family", "Segoe UI")
    en_color = theme.get("en_color", "#00E5FF")
    es_color = theme.get("es_color", "#FFE600")
    single_color = theme.get("single_color", theme.get("text_color", "#FFE600"))
    sec_color = theme.get("secondary_text_color", "#A0A0A0")
    line_height_pct = int(line_spacing * 100)

    if is_win98:
        # --- AUTENTICO WINDOWS 98 RETRO ---
        return f"""
            #containerFrame {{
                background-color: #C0C0C0;
                border-top: 2px solid #FFFFFF;
                border-left: 2px solid #FFFFFF;
                border-right: 2px solid #000000;
                border-bottom: 2px solid #000000;
                border-radius: 0px;
            }}
            #titleLabel {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #000080, stop:1 #1084D0);
                color: #FFFFFF;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 11px;
                font-weight: bold;
                padding: 3px 6px;
                border-radius: 0px;
            }}
            #statusBadge {{
                background-color: #C0C0C0;
                color: #000080;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 10px;
                font-weight: bold;
                padding: 2px 6px;
                border-top: 1px solid #808080;
                border-left: 1px solid #808080;
                border-right: 1px solid #FFFFFF;
                border-bottom: 1px solid #FFFFFF;
                border-radius: 0px;
            }}
            #enHeaderLabel {{
                color: #000080;
                background-color: #D4D0C8;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 11px;
                font-weight: bold;
                padding: 2px 6px;
                border-top: 1px solid #FFFFFF;
                border-left: 1px solid #FFFFFF;
                border-right: 1px solid #808080;
                border-bottom: 1px solid #808080;
                border-radius: 0px;
            }}
            #esHeaderLabel {{
                color: #800000;
                background-color: #D4D0C8;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 11px;
                font-weight: bold;
                padding: 2px 6px;
                border-top: 1px solid #FFFFFF;
                border-left: 1px solid #FFFFFF;
                border-right: 1px solid #808080;
                border-bottom: 1px solid #808080;
                border-radius: 0px;
            }}
            #verticalDivider {{
                background-color: #808080;
                color: #808080;
                width: 2px;
                border-right: 1px solid #FFFFFF;
            }}
            #footerInfo {{
                color: {sec_color};
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 10px;
                padding: 1px 4px;
                background-color: #D4D0C8;
                border-top: 1px solid #808080;
                border-left: 1px solid #808080;
                border-right: 1px solid #FFFFFF;
                border-bottom: 1px solid #FFFFFF;
                border-radius: 0px;
            }}
            #captionDisplayEN {{
                background-color: #FFFFFF;
                color: {en_color};
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: {font_size}px;
                font-weight: bold;
                line-height: {line_height_pct}%;
                padding: 4px;
                border-top: 2px solid #808080;
                border-left: 2px solid #808080;
                border-right: 2px solid #FFFFFF;
                border-bottom: 2px solid #FFFFFF;
                border-radius: 0px;
                selection-background-color: #000080;
                selection-color: #FFFFFF;
            }}
            #captionDisplayES {{
                background-color: #FFFFFF;
                color: {es_color};
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: {font_size}px;
                font-weight: bold;
                line-height: {line_height_pct}%;
                padding: 4px;
                border-top: 2px solid #808080;
                border-left: 2px solid #808080;
                border-right: 2px solid #FFFFFF;
                border-bottom: 2px solid #FFFFFF;
                border-radius: 0px;
                selection-background-color: #800000;
                selection-color: #FFFFFF;
            }}
            #captionDisplaySingle {{
                background-color: #FFFFFF;
                color: {single_color};
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: {font_size}px;
                font-weight: bold;
                line-height: {line_height_pct}%;
                padding: 4px;
                border-top: 2px solid #808080;
                border-left: 2px solid #808080;
                border-right: 2px solid #FFFFFF;
                border-bottom: 2px solid #FFFFFF;
                border-radius: 0px;
                selection-background-color: #000080;
                selection-color: #FFFFFF;
            }}
            QPushButton {{
                background-color: #C0C0C0;
                color: #000000;
                border-top: 2px solid #FFFFFF;
                border-left: 2px solid #FFFFFF;
                border-right: 2px solid #404040;
                border-bottom: 2px solid #404040;
                border-radius: 0px;
                padding: 2px 5px;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 11px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #D4D0C8;
            }}
            QPushButton:pressed {{
                background-color: #B0B0B0;
                border-top: 2px solid #404040;
                border-left: 2px solid #404040;
                border-right: 2px solid #FFFFFF;
                border-bottom: 2px solid #FFFFFF;
                padding-top: 3px;
                padding-left: 8px;
            }}
            #btnEngine {{
                background-color: #D4D0C8;
                font-weight: bold;
            }}
            #btnMode {{
                background-color: #D4D0C8;
                color: #000080;
                font-weight: bold;
            }}
            #btnOpaque {{
                background-color: {"#B0B0B0" if is_opaque else "#C0C0C0"};
                border-top: 2px solid {"#404040" if is_opaque else "#FFFFFF"};
                border-left: 2px solid {"#404040" if is_opaque else "#FFFFFF"};
                border-right: 2px solid {"#FFFFFF" if is_opaque else "#404040"};
                border-bottom: 2px solid {"#FFFFFF" if is_opaque else "#404040"};
                color: {"#000080" if is_opaque else "#000000"};
            }}
            #btnNotes {{
                background-color: #C0C0C0;
                color: #000000;
            }}
            #btnNotes[active="true"] {{
                background-color: #B0B0B0;
                border-top: 2px solid #404040;
                border-left: 2px solid #404040;
                border-right: 2px solid #FFFFFF;
                border-bottom: 2px solid #FFFFFF;
                color: #000080;
            }}
            #closeButton {{
                background-color: #C0C0C0;
                color: #000000;
                border-top: 2px solid #FFFFFF;
                border-left: 2px solid #FFFFFF;
                border-right: 2px solid #000000;
                border-bottom: 2px solid #000000;
                font-weight: bold;
                border-radius: 0px;
                padding: 1px 6px;
            }}
            #closeButton:hover {{
                background-color: #E81123;
                color: #FFFFFF;
            }}
            #closeButton:pressed {{
                border-top: 2px solid #000000;
                border-left: 2px solid #000000;
                border-right: 2px solid #FFFFFF;
                border-bottom: 2px solid #FFFFFF;
            }}
            #btnScrollBottom {{
                background-color: #C0C0C0;
                color: #000080;
                border-top: 2px solid #FFFFFF;
                border-left: 2px solid #FFFFFF;
                border-right: 2px solid #404040;
                border-bottom: 2px solid #404040;
                border-radius: 0px;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 11px;
                font-weight: bold;
                padding: 2px 6px;
            }}
            #btnScrollBottom:hover {{
                background-color: #D4D0C8;
            }}
            #btnScrollBottom:pressed {{
                border-top: 2px solid #404040;
                border-left: 2px solid #404040;
                border-right: 2px solid #FFFFFF;
                border-bottom: 2px solid #FFFFFF;
            }}
            QScrollBar:vertical {{
                border: 1px solid #808080;
                background: #D4D0C8;
                width: 14px;
                margin: 0px;
                border-radius: 0px;
            }}
            QScrollBar::handle:vertical {{
                background: #C0C0C0;
                min-height: 20px;
                border-top: 1px solid #FFFFFF;
                border-left: 1px solid #FFFFFF;
                border-right: 1px solid #404040;
                border-bottom: 1px solid #404040;
                border-radius: 0px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: #D4D0C8;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            #translationDivider {{
                background-color: #808080;
                border-bottom: 1px solid #FFFFFF;
                max-height: 2px;
                margin: 4px 0px;
            }}
            #translationHeaderLabel {{
                color: #000080;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 10px;
                font-weight: bold;
                padding: 1px 4px;
            }}
            #translationStatusLabel {{
                color: #800000;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 10px;
                font-style: italic;
                padding: 1px 4px;
            }}
            #transEnHeader {{
                color: #000080;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 10px;
                font-weight: bold;
                padding: 1px 4px;
                border-bottom: 1px solid #808080;
            }}
            #transEsHeader {{
                color: #800000;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 10px;
                font-weight: bold;
                padding: 1px 4px;
                border-bottom: 1px solid #808080;
            }}
            #transDisplayEN {{
                background-color: #F8F8F8;
                color: #000080;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: {trans_font_size}px;
                font-weight: 500;
                font-style: italic;
                line-height: {line_height_pct}%;
                padding: 3px;
                border-top: 1px solid #808080;
                border-left: 1px solid #808080;
                border-right: 1px solid #FFFFFF;
                border-bottom: 1px solid #FFFFFF;
                border-radius: 0px;
                selection-background-color: #000080;
                selection-color: #FFFFFF;
            }}
            #transDisplayES {{
                background-color: #F8F8F8;
                color: #800000;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: {trans_font_size}px;
                font-weight: 500;
                font-style: italic;
                line-height: {line_height_pct}%;
                padding: 3px;
                border-top: 1px solid #808080;
                border-left: 1px solid #808080;
                border-right: 1px solid #FFFFFF;
                border-bottom: 1px solid #FFFFFF;
                border-radius: 0px;
                selection-background-color: #800000;
                selection-color: #FFFFFF;
            }}
            #transDisplaySingle {{
                background-color: #F8F8F8;
                color: #222222;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: {trans_font_size}px;
                font-weight: 500;
                font-style: italic;
                line-height: {line_height_pct}%;
                padding: 3px;
                border-top: 1px solid #808080;
                border-left: 1px solid #808080;
                border-right: 1px solid #FFFFFF;
                border-bottom: 1px solid #FFFFFF;
                border-radius: 0px;
                selection-background-color: #000080;
                selection-color: #FFFFFF;
            }}
            #btnTranslation {{
                background-color: #C0C0C0;
                color: #000000;
            }}
            #btnTransFontMinus, #btnTransFontPlus {{
                background-color: #C0C0C0;
                color: #000080;
                font-size: 11px;
                font-weight: bold;
            }}
            QMenu {{
                background-color: #C0C0C0;
                color: #000000;
                border-top: 2px solid #FFFFFF;
                border-left: 2px solid #FFFFFF;
                border-right: 2px solid #000000;
                border-bottom: 2px solid #000000;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 11px;
                padding: 2px;
            }}
            QMenu::item {{
                padding: 4px 20px 4px 20px;
            }}
            QMenu::item:selected {{
                background-color: #000080;
                color: #FFFFFF;
            }}
        """

    # --- TEMAS MODERNOS / DARK GLASSMORPHISM / LIGHT ---
    bg_color = theme["bg_opaque"] if is_opaque else theme["background_color"]
    border_color = theme["border_color"]
    is_light = (theme_id == "light")

    return f"""
        #containerFrame {{
            background-color: {bg_color};
            border: 1.5px solid {border_color};
            border-radius: 12px;
        }}
        #titleLabel {{
            color: {'#111111' if is_light else '#FFFFFF'};
            font-family: '{font_family}', sans-serif;
            font-size: 13px;
            font-weight: bold;
        }}
        #statusBadge {{
            color: {'#0047AB' if is_light else '#A0C0FF'};
            font-family: '{font_family}', sans-serif;
            font-size: 11px;
            padding: 2px 6px;
            background-color: {'rgba(0, 0, 0, 0.06)' if is_light else 'rgba(255, 255, 255, 0.08)'};
            border-radius: 4px;
        }}
        #enHeaderLabel {{
            color: {en_color};
            font-family: '{font_family}', sans-serif;
            font-size: 11px;
            font-weight: bold;
            padding: 2px 4px;
            border-bottom: 1px solid {en_color}4D;
        }}
        #esHeaderLabel {{
            color: {es_color};
            font-family: '{font_family}', sans-serif;
            font-size: 11px;
            font-weight: bold;
            padding: 2px 4px;
            border-bottom: 1px solid {es_color}4D;
        }}
        #verticalDivider {{
            color: {'rgba(0, 0, 0, 0.15)' if is_light else 'rgba(255, 255, 255, 0.15)'};
            background-color: {'rgba(0, 0, 0, 0.15)' if is_light else 'rgba(255, 255, 255, 0.15)'};
            width: 1px;
        }}
        #footerInfo {{
            color: {sec_color};
            font-family: '{font_family}', sans-serif;
            font-size: 10px;
        }}
        #captionDisplayEN {{
            background-color: transparent;
            color: {en_color};
            font-family: '{font_family}', sans-serif;
            font-size: {font_size}px;
            font-weight: 600;
            line-height: {line_height_pct}%;
            padding: 2px;
            selection-background-color: {en_color};
            selection-color: #000000;
        }}
        #captionDisplayES {{
            background-color: transparent;
            color: {es_color};
            font-family: '{font_family}', sans-serif;
            font-size: {font_size}px;
            font-weight: 600;
            line-height: {line_height_pct}%;
            padding: 2px;
            selection-background-color: {es_color};
            selection-color: #000000;
        }}
        #captionDisplaySingle {{
            background-color: transparent;
            color: {single_color};
            font-family: '{font_family}', sans-serif;
            font-size: {font_size}px;
            font-weight: 600;
            line-height: {line_height_pct}%;
            padding: 2px;
            selection-background-color: {single_color};
            selection-color: #000000;
        }}
        QPushButton {{
            background-color: {'rgba(0, 0, 0, 0.05)' if is_light else 'rgba(255, 255, 255, 0.10)'};
            color: {'#222222' if is_light else '#EEEEEE'};
            border: 1px solid {'rgba(0, 0, 0, 0.15)' if is_light else 'rgba(255, 255, 255, 0.18)'};
            border-radius: 5px;
            padding: 3px 6px;
            font-family: '{font_family}', sans-serif;
            font-size: 11px;
            font-weight: 500;
        }}
        QPushButton:hover {{
            background-color: {en_color}33;
            color: {'#000000' if is_light else '#FFFFFF'};
            border: 1px solid {en_color};
        }}
        QPushButton:pressed {{
            background-color: {en_color}66;
        }}
        #btnEngine {{
            background-color: {es_color}33;
            border: 1px solid {es_color}80;
            font-weight: bold;
        }}
        #btnMode {{
            background-color: {en_color}24;
            color: {'#003366' if is_light else en_color};
            border: 1px solid {en_color}75;
            font-weight: bold;
        }}
        #btnMode:hover {{
            background-color: {en_color}44;
            color: {'#000000' if is_light else '#FFFFFF'};
            border: 1px solid {en_color};
        }}
        #btnOpaque {{
            background-color: {f"{es_color}33" if is_opaque else ('rgba(0, 0, 0, 0.05)' if is_light else 'rgba(255, 255, 255, 0.10)')};
            color: {es_color if is_opaque else ('#222222' if is_light else '#EEEEEE')};
            border: 1px solid {f"{es_color}99" if is_opaque else ('rgba(0, 0, 0, 0.15)' if is_light else 'rgba(255, 255, 255, 0.18)')};
            font-weight: {"bold" if is_opaque else "500"};
        }}
        #btnOpaque:hover {{
            background-color: {es_color}55;
            color: {'#000000' if is_light else '#FFFFFF'};
            border: 1px solid {es_color};
        }}
        #btnNotes {{
            background-color: {'rgba(0, 0, 0, 0.05)' if is_light else 'rgba(255, 255, 255, 0.10)'};
            color: {'#222222' if is_light else '#EEEEEE'};
            border: 1px solid {'rgba(0, 0, 0, 0.15)' if is_light else 'rgba(255, 255, 255, 0.18)'};
            font-weight: 500;
        }}
        #btnNotes[active="true"] {{
            background-color: {es_color}33;
            color: {'#111111' if is_light else es_color};
            border: 1px solid {es_color}99;
            font-weight: bold;
        }}
        #btnNotes:hover {{
            background-color: {es_color}55;
            color: {'#000000' if is_light else '#FFFFFF'};
            border: 1px solid {es_color};
        }}
        #closeButton {{
            background-color: rgba(230, 40, 40, 0.25);
            border: 1px solid rgba(250, 60, 60, 0.5);
            color: {'#B00020' if is_light else '#FFFFFF'};
            font-weight: bold;
            padding: 3px 7px;
        }}
        #closeButton:hover {{
            background-color: rgba(230, 40, 40, 0.85);
            border: 1px solid #FF3333;
            color: #FFFFFF;
        }}
        #btnScrollBottom {{
            background-color: {'#E0E5EC' if is_light else 'rgba(20, 24, 35, 0.92)'};
            color: {es_color};
            border: 1px solid {es_color};
            border-radius: 12px;
            font-family: '{font_family}', sans-serif;
            font-size: 11px;
            font-weight: bold;
            padding: 2px 8px;
        }}
        #btnScrollBottom:hover {{
            background-color: {es_color}44;
            color: {'#000000' if is_light else '#FFFFFF'};
        }}
        QScrollBar:vertical {{
            border: none;
            background: {'rgba(0, 0, 0, 0.08)' if is_light else 'rgba(0, 0, 0, 0.2)'};
            width: 6px;
            margin: 0px;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical {{
            background: {es_color}66;
            min-height: 20px;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {es_color};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
        #translationDivider {{
            color: {'rgba(0, 0, 0, 0.12)' if is_light else 'rgba(255, 255, 255, 0.12)'};
            background-color: {'rgba(0, 0, 0, 0.12)' if is_light else 'rgba(255, 255, 255, 0.12)'};
            max-height: 1px;
            margin: 4px 0px;
        }}
        #translationHeaderLabel {{
            color: {'#444444' if is_light else 'rgba(255, 255, 255, 0.70)'};
            font-family: '{font_family}', sans-serif;
            font-size: 10px;
            font-weight: bold;
            padding: 1px 4px;
        }}
        #translationStatusLabel {{
            color: {es_color};
            font-family: '{font_family}', sans-serif;
            font-size: 10px;
            font-style: italic;
            padding: 1px 4px;
        }}
        #transEnHeader {{
            color: {en_color};
            font-family: '{font_family}', sans-serif;
            font-size: 10px;
            font-weight: bold;
            padding: 1px 4px;
            border-bottom: 1px solid {en_color}33;
        }}
        #transEsHeader {{
            color: {es_color};
            font-family: '{font_family}', sans-serif;
            font-size: 10px;
            font-weight: bold;
            padding: 1px 4px;
            border-bottom: 1px solid {es_color}33;
        }}
        #transDisplayEN {{
            background-color: {'rgba(0, 0, 0, 0.04)' if is_light else 'rgba(0, 0, 0, 0.15)'};
            color: {en_color};
            font-family: '{font_family}', sans-serif;
            font-size: {trans_font_size}px;
            font-weight: 500;
            font-style: italic;
            line-height: {line_height_pct}%;
            padding: 2px;
            selection-background-color: {en_color};
            selection-color: #000000;
        }}
        #transDisplayES {{
            background-color: {'rgba(0, 0, 0, 0.04)' if is_light else 'rgba(0, 0, 0, 0.15)'};
            color: {es_color};
            font-family: '{font_family}', sans-serif;
            font-size: {trans_font_size}px;
            font-weight: 500;
            font-style: italic;
            line-height: {line_height_pct}%;
            padding: 2px;
            selection-background-color: {es_color};
            selection-color: #000000;
        }}
        #transDisplaySingle {{
            background-color: {'rgba(0, 0, 0, 0.04)' if is_light else 'rgba(0, 0, 0, 0.15)'};
            color: {single_color};
            font-family: '{font_family}', sans-serif;
            font-size: {trans_font_size}px;
            font-weight: 500;
            font-style: italic;
            line-height: {line_height_pct}%;
            padding: 2px;
            selection-background-color: {single_color};
            selection-color: #000000;
        }}
        #btnTranslation {{
            background-color: {en_color}22;
            border: 1px solid {en_color}55;
            color: {'#111111' if is_light else '#CCDDEE'};
            font-weight: 500;
        }}
        #btnTranslation:hover {{
            background-color: {en_color}44;
            border: 1px solid {en_color};
            color: {'#000000' if is_light else '#FFFFFF'};
        }}
        #btnTransFontMinus, #btnTransFontPlus {{
            background-color: {en_color}22;
            border: 1px solid {en_color}55;
            color: {'#111111' if is_light else '#CCDDEE'};
            font-size: 11px;
            font-weight: bold;
            padding: 2px 7px;
            border-radius: 4px;
        }}
        #btnTransFontMinus:hover, #btnTransFontPlus:hover {{
            background-color: {en_color}44;
            border: 1px solid {en_color};
            color: {'#000000' if is_light else '#FFFFFF'};
        }}
        #btnCopyTransES, #btnCopyTransEN {{
            background-color: {'rgba(0, 0, 0, 0.05)' if is_light else 'rgba(255, 255, 255, 0.08)'};
            border: 1px solid {'rgba(0, 0, 0, 0.15)' if is_light else 'rgba(255, 255, 255, 0.18)'};
            color: {'#222222' if is_light else '#DDDDDD'};
            font-size: 10px;
            font-weight: 500;
            padding: 2px 7px;
            border-radius: 4px;
        }}
        #btnCopyTransES:hover, #btnCopyTransEN:hover {{
            background-color: {en_color}33;
            border: 1px solid {en_color}99;
            color: {'#000000' if is_light else '#FFFFFF'};
        }}
        QMenu {{
            background-color: {'#FFFFFF' if is_light else '#161922'};
            color: {'#111111' if is_light else '#EEEEEE'};
            border: 1px solid {border_color};
            border-radius: 8px;
            padding: 4px;
            font-family: '{font_family}', sans-serif;
            font-size: 11px;
        }}
        QMenu::item {{
            padding: 6px 20px 6px 20px;
            border-radius: 4px;
        }}
        QMenu::item:selected {{
            background-color: {en_color}33;
            color: {'#000000' if is_light else '#FFFFFF'};
        }}
    """


def generate_notes_theme_qss(
    theme_id: str,
    font_size: int,
    is_opaque: bool,
    custom_font_family: str = None
) -> str:
    """
    Generates minimalist Qt StyleSheet (QSS) for the companion NotesWindow,
    strictly following the active visual theme with zero distracting chrome.
    """
    theme = get_theme(theme_id)
    is_win98 = theme.get("is_retro_win98", False)
    font_family = custom_font_family or theme.get("font_family", "Segoe UI")
    en_color = theme.get("en_color", "#00E5FF")
    es_color = theme.get("es_color", "#FFE600")
    sec_color = theme.get("secondary_text_color", "#A0A0A0")

    if is_win98:
        return f"""
            #notesContainerFrame {{
                background-color: #C0C0C0;
                border-top: 2px solid #FFFFFF;
                border-left: 2px solid #FFFFFF;
                border-right: 2px solid #000000;
                border-bottom: 2px solid #000000;
                border-radius: 0px;
            }}
            #notesDragHandle {{
                background-color: #C0C0C0;
                border-radius: 0px;
            }}
            #notesGripDots {{
                color: #808080;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 10px;
                font-weight: bold;
                background: transparent;
            }}
            #notesDragHandle:hover #notesGripDots {{
                color: #000080;
            }}
            #notesEditor {{
                background-color: #FFFFFF;
                color: #000000;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: {font_size}px;
                padding: 4px;
                border-top: 2px solid #808080;
                border-left: 2px solid #808080;
                border-right: 2px solid #FFFFFF;
                border-bottom: 2px solid #FFFFFF;
                border-radius: 0px;
                selection-background-color: #000080;
                selection-color: #FFFFFF;
            }}
            QScrollBar:vertical {{
                border: 1px solid #808080;
                background: #D4D0C8;
                width: 14px;
                margin: 0px;
                border-radius: 0px;
            }}
            QScrollBar::handle:vertical {{
                background: #C0C0C0;
                min-height: 20px;
                border-top: 1px solid #FFFFFF;
                border-left: 1px solid #FFFFFF;
                border-right: 1px solid #404040;
                border-bottom: 1px solid #404040;
                border-radius: 0px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: #D4D0C8;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            QMenu {{
                background-color: #C0C0C0;
                color: #000000;
                border-top: 2px solid #FFFFFF;
                border-left: 2px solid #FFFFFF;
                border-right: 2px solid #000000;
                border-bottom: 2px solid #000000;
                font-family: '{font_family}', 'Tahoma', sans-serif;
                font-size: 11px;
                padding: 2px;
            }}
            QMenu::item {{
                padding: 4px 20px 4px 20px;
            }}
            QMenu::item:selected {{
                background-color: #000080;
                color: #FFFFFF;
            }}
        """

    bg_color = theme["bg_opaque"] if is_opaque else theme["background_color"]
    border_color = theme["border_color"]
    is_light = (theme_id == "light")
    if theme_id == "matrix":
        editor_color = "#00FF66"
    elif is_light:
        editor_color = "#111111"
    else:
        editor_color = "#ECEFF4"

    return f"""
        #notesContainerFrame {{
            background-color: {bg_color};
            border: 1.5px solid {border_color};
            border-radius: 12px;
        }}
        #notesDragHandle {{
            background-color: transparent;
            border-radius: 6px;
        }}
        #notesGripDots {{
            color: {sec_color};
            font-family: '{font_family}', sans-serif;
            font-size: 11px;
            font-weight: bold;
            background: transparent;
        }}
        #notesDragHandle:hover #notesGripDots {{
            color: {en_color};
        }}
        #notesEditor {{
            background-color: transparent;
            color: {editor_color};
            font-family: '{font_family}', sans-serif;
            font-size: {font_size}px;
            padding: 2px 4px;
            border: none;
            selection-background-color: {en_color};
            selection-color: #000000;
        }}
        QScrollBar:vertical {{
            border: none;
            background: {'rgba(0, 0, 0, 0.08)' if is_light else 'rgba(0, 0, 0, 0.2)'};
            width: 6px;
            margin: 0px;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical {{
            background: {es_color}66;
            min-height: 20px;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {es_color};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
        QMenu {{
            background-color: {'#FFFFFF' if is_light else '#161922'};
            color: {'#111111' if is_light else '#EEEEEE'};
            border: 1px solid {border_color};
            border-radius: 8px;
            padding: 4px;
            font-family: '{font_family}', sans-serif;
            font-size: 11px;
        }}
        QMenu::item {{
            padding: 6px 20px 6px 20px;
            border-radius: 4px;
        }}
        QMenu::item:selected {{
            background-color: {en_color}33;
            color: {'#000000' if is_light else '#FFFFFF'};
        }}
    """
