"""
Setup script to download and install Argos Translate language packs
for offline translation.

Run with no arguments to install default EN<->ES packs:
    python setup_translator.py

Or specify additional language codes to bridge with English (e.g. Japanese, French):
    python setup_translator.py ja fr

Requires: pip install argostranslate
"""
import os
import sys

from translator import (
    download_argos_language_pack,
    get_installed_argos_languages,
    is_translation_available,
)

# Fix Windows console encoding for emoji/unicode output
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        os.environ.setdefault("PYTHONIOENCODING", "utf-8")


def main():
    if not is_translation_available():
        print("ERROR: argostranslate is not installed.")
        print("Run: pip install argostranslate")
        sys.exit(1)

    target_codes = sys.argv[1:] if len(sys.argv) > 1 else ["en"]
    for code in target_codes:
        print(f"\n=== Installing Argos Translate packs for '{code.upper()}' ===")
        ok, msg = download_argos_language_pack(code, progress_callback=print)
        prefix = "[OK]" if ok else "[ERROR]"
        print(f"{prefix} {msg}")

    installed = get_installed_argos_languages()
    print(f"\nInstalled Argos languages: {installed}")


if __name__ == "__main__":
    main()
