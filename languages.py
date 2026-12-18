"""
Central Language Catalog & Metadata Helpers for Multilingual Live Captions.
Supports Whisper's 99-language output and dynamic Dual-Pane / Universal routing.
"""
from typing import Dict, List, Optional, Tuple

# (code, flag, spanish_name, short_code)
SUPPORTED_LANGUAGES: List[Tuple[str, str, str, str]] = [
    ("en", "🇺🇸", "Inglés", "EN"),
    ("es", "🇪🇸", "Español", "ES"),
    ("ja", "🇯🇵", "Japonés", "JA"),
    ("ko", "🇰🇷", "Coreano", "KO"),
    ("zh", "🇨🇳", "Chino", "ZH"),
    ("fr", "🇫🇷", "Francés", "FR"),
    ("de", "🇩🇪", "Alemán", "DE"),
    ("pt", "🇧🇷", "Portugués", "PT"),
    ("it", "🇮🇹", "Italiano", "IT"),
    ("ru", "🇷🇺", "Ruso", "RU"),
    ("ar", "🇸🇦", "Árabe", "AR"),
    ("hi", "🇮🇳", "Hindi", "HI"),
    ("nl", "🇳🇱", "Neerlandés", "NL"),
    ("pl", "🇵🇱", "Polaco", "PL"),
    ("tr", "🇹🇷", "Turco", "TR"),
]

_LANG_LOOKUP: Dict[str, Tuple[str, str, str]] = {
    code: (flag, name, short) for code, flag, name, short in SUPPORTED_LANGUAGES
}

CJK_LANGS = {"ja", "zh", "ko"}
NO_SPACE_CJK = {"ja", "zh"}


def normalize_lang_code(code: Optional[str]) -> str:
    """Normalizes locale codes like 'en-US' or 'ES' into lowercase 2-letter codes."""
    if not code:
        return ""
    cleaned = code.strip().lower().replace("_", "-")
    if not cleaned:
        return ""
    primary = cleaned.split("-")[0]
    return primary


def get_language_info(code: Optional[str]) -> Tuple[str, str, str]:
    """Returns (flag, spanish_name, short_code) for a language code."""
    norm = normalize_lang_code(code)
    if norm in _LANG_LOOKUP:
        return _LANG_LOOKUP[norm]
    if norm:
        upper = norm.upper()
        return ("🌐", upper, upper)
    return ("🌐", "Auto", "AUTO")


def format_language_option(code: Optional[str]) -> str:
    """Formats a language for UI dropdowns, e.g. '🇯🇵 Japonés (JA)'."""
    flag, name, short = get_language_info(code)
    return f"{flag} {name} ({short})"
