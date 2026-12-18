"""
Offline Translation Module with Turn-Based Context Accumulation.
Uses Argos Translate (CTranslate2 backend) for HIPAA-compliant local translation.
Supports configurable language pairs, automatic pivoting through English when
needed, Whisper loop filtering, dramatic-pause fragment stitching, and
asynchronous background execution.

Falls back gracefully: if argostranslate is not installed, translation is silently disabled.
"""
from abc import ABC, abstractmethod
from collections import deque
import logging
import re
import threading
import time
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

from languages import normalize_lang_code
from text_sanitizer import (
    TranscriptSanitizer,
    has_open_ending,
    looks_like_continuation,
    split_stable_and_active_sentences,
    stitch_fragments,
)

logger = logging.getLogger("Translator")

# Backward-compatible alias
_has_open_ending = has_open_ending

# --- Graceful Import ---
_ARGOS_AVAILABLE = False
try:
    import argostranslate.package
    import argostranslate.settings
    import argostranslate.translate
    # Critical fix: "auto" compute_type causes int8 quantization overflow in CTranslate2
    # on certain CPU architectures for Opus-MT models (e.g. ES->EN), leading to
    # repetition loops (e.g. 'mainstre@@'). "default" uses full precision
    # which executes cleanly and produces accurate translations.
    argostranslate.settings.compute_type = "default"
    _ARGOS_AVAILABLE = True
except ImportError:
    logger.info("argostranslate not installed. Offline translation will be disabled.")


def is_translation_available() -> bool:
    """Returns True if argostranslate is installed."""
    return _ARGOS_AVAILABLE


def get_installed_argos_languages() -> List[str]:
    """Returns sorted list of installed Argos language codes (e.g. ['en', 'es'])."""
    if not _ARGOS_AVAILABLE:
        return []
    try:
        installed = argostranslate.translate.get_installed_languages()
        return sorted({normalize_lang_code(lang.code) for lang in installed if lang.code})
    except Exception:
        return []


def get_installed_argos_pairs() -> List[Tuple[str, str]]:
    """Returns installed (from_code, to_code) Argos translation pairs."""
    if not _ARGOS_AVAILABLE:
        return []
    try:
        installed = argostranslate.translate.get_installed_languages()
        pairs: List[Tuple[str, str]] = []
        for src in installed:
            src_code = normalize_lang_code(src.code)
            for t in getattr(src, "translations_from", []):
                tgt_code = normalize_lang_code(getattr(t.to_lang, "code", ""))
                if src_code and tgt_code and src_code != tgt_code:
                    pairs.append((src_code, tgt_code))
        return sorted(set(pairs))
    except Exception:
        return []


def are_language_packs_installed() -> bool:
    """Checks if at least two Argos languages are installed without loading models."""
    codes = set(get_installed_argos_languages())
    if "en" in codes and "es" in codes:
        return True
    return len(codes) >= 2


def download_argos_language_pack(
    lang_code: str,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> Tuple[bool, str]:
    """
    Downloads and installs Argos Translate packages bridging `lang_code` with English
    (and EN<->ES when `lang_code == 'en'`). Returns (success, status_message).
    """
    if not _ARGOS_AVAILABLE:
        return False, "argostranslate no está instalado."

    code = normalize_lang_code(lang_code)
    if not code:
        return False, "Código de idioma inválido."

    def _notify(msg: str):
        if progress_callback:
            try:
                progress_callback(msg)
            except Exception:
                pass

    try:
        _notify("Actualizando índice de paquetes Argos...")
        argostranslate.package.update_package_index()
        available_packages = argostranslate.package.get_available_packages()

        if code == "en":
            matches = [
                pkg
                for pkg in available_packages
                if (pkg.from_code == "en" and pkg.to_code == "es")
                or (pkg.from_code == "es" and pkg.to_code == "en")
            ]
        else:
            matches = [
                pkg
                for pkg in available_packages
                if (pkg.from_code == code and pkg.to_code == "en")
                or (pkg.from_code == "en" and pkg.to_code == code)
            ]

        if not matches:
            return False, f"No hay paquetes Argos disponibles para '{code.upper()}'."

        installed_count = 0
        for pkg in matches:
            _notify(f"Descargando {pkg.from_name} → {pkg.to_name}...")
            download_path = pkg.download()
            argostranslate.package.install_from_path(download_path)
            installed_count += 1

        return True, (
            f"Instalados {installed_count} paquete(s) para '{code.upper()}'. "
            f"Idiomas disponibles: {', '.join(c.upper() for c in get_installed_argos_languages())}"
        )
    except Exception as e:
        logger.error(f"Error descargando paquete Argos ({code}): {e}", exc_info=True)
        return False, f"Error descargando '{code.upper()}': {e}"


class BaseTranslator(ABC):
    """Abstract interface for local translation backends (Argos Translate, local LLM, etc.)."""

    supports_context: bool = False

    @property
    @abstractmethod
    def is_ready(self) -> bool:
        """True if the translation backend is initialized and ready."""

    @abstractmethod
    def translate(
        self,
        text: str,
        source_lang: str,
        context: Optional[str] = None,
        target_lang: Optional[str] = None,
    ) -> Optional[str]:
        """Translates text from source_lang to target_lang (or opposite default)."""

    def warmup(self) -> None:
        """Optional warmup hook to pre-initialize tokenizers/sentence splitters."""
        return None

    @abstractmethod
    def unload(self) -> None:
        """Unloads models and releases memory."""


class OfflineTranslator(BaseTranslator):
    """
    Provides offline translation using locally-installed Argos Translate models.
    Supports any installed pair directly or via automatic 2-step pivot through English.
    Thread-safe. Supports on-demand loading, reloading, warmup, and unloading.
    """

    supports_context: bool = False

    def __init__(self, load_immediately: bool = True):
        self._languages_loaded = False
        self._lang_map: Dict[str, Any] = {}
        self._pair_cache: Dict[Tuple[str, str], Any] = {}
        self._en_to_es = None
        self._es_to_en = None
        self._lock = threading.Lock()
        if load_immediately and _ARGOS_AVAILABLE:
            self.load_translation_pairs()

    def load_translation_pairs(self) -> bool:
        """Loads all installed Argos languages. Returns True if at least 2 languages are ready."""
        if not _ARGOS_AVAILABLE:
            return False
        with self._lock:
            if self._languages_loaded:
                return True
            try:
                installed = argostranslate.translate.get_installed_languages()
                lang_map = {
                    normalize_lang_code(lang.code): lang
                    for lang in installed
                    if getattr(lang, "code", None)
                }
                self._lang_map = lang_map
                self._pair_cache.clear()

                if "en" in lang_map and "es" in lang_map:
                    self._en_to_es = lang_map["en"].get_translation(lang_map["es"])
                    self._es_to_en = lang_map["es"].get_translation(lang_map["en"])
                else:
                    self._en_to_es = None
                    self._es_to_en = None

                if len(lang_map) >= 2:
                    self._languages_loaded = True
                    logger.info(
                        "Offline translator loaded languages: %s",
                        ", ".join(sorted(lang_map.keys())),
                    )
                    return True

                available_codes = sorted(lang_map.keys())
                logger.warning(
                    f"Fewer than 2 Argos language packs installed. Available: {available_codes}. "
                    "Run setup_translator.py or download packs in Settings."
                )
                return False
            except Exception as e:
                logger.error(f"Error loading translation pairs: {e}", exc_info=True)
                return False

    def reload_translation_pairs(self) -> bool:
        """Reloads installed Argos languages (e.g. after downloading new language packs)."""
        with self._lock:
            self._languages_loaded = False
            self._lang_map = {}
            self._pair_cache.clear()
            self._en_to_es = None
            self._es_to_en = None
        return self.load_translation_pairs()

    def _load_translation_pairs(self) -> bool:
        """Compatibility wrapper for load_translation_pairs."""
        return self.load_translation_pairs()

    def _get_pair_translator_locked(self, src: str, tgt: str) -> Any:
        """
        Resolves a direct translation object or a 2-step pivot tuple (src->en, en->tgt).
        Must be called with self._lock held.
        """
        key = (src, tgt)
        if key in self._pair_cache:
            return self._pair_cache[key]

        src_obj = self._lang_map.get(src)
        tgt_obj = self._lang_map.get(tgt)
        if src_obj is None or tgt_obj is None:
            return None

        direct = None
        try:
            direct = src_obj.get_translation(tgt_obj)
        except Exception:
            direct = None

        if direct is not None:
            self._pair_cache[key] = direct
            return direct

        # Explicit 2-hop pivot via English when no direct pair exists
        en_obj = self._lang_map.get("en")
        if en_obj is not None and src != "en" and tgt != "en":
            try:
                t1 = src_obj.get_translation(en_obj)
                t2 = en_obj.get_translation(tgt_obj)
                if t1 is not None and t2 is not None:
                    pivot = (t1, t2)
                    self._pair_cache[key] = pivot
                    return pivot
            except Exception:
                pass

        return None

    def warmup(self) -> None:
        """Pre-initializes Stanza sentence splitters for installed primary languages."""
        with self._lock:
            if not self._languages_loaded:
                return
            try:
                if self._en_to_es:
                    self._en_to_es.translate("OK.")
                if self._es_to_en:
                    self._es_to_en.translate("Sí.")
                logger.debug("Offline translator warmup completed.")
            except Exception as e:
                logger.debug(f"Offline translator warmup skipped: {e}")

    def unload(self):
        """Unloads language pairs from memory to free RAM and VRAM."""
        with self._lock:
            self._lang_map = {}
            self._pair_cache.clear()
            self._en_to_es = None
            self._es_to_en = None
            self._languages_loaded = False
        import gc

        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
        logger.info("Offline translator models unloaded and memory freed.")

    @property
    def is_ready(self) -> bool:
        """True if translation models are loaded."""
        return self._languages_loaded and len(self._lang_map) >= 2

    @staticmethod
    def _sanitize_output(text: str, source_text: str) -> Optional[str]:
        """
        Validates translation output. Returns None if the output looks like
        a hallucination (repeated garbage tokens from the decoder).
        """
        if not text or not text.strip():
            return None
        text = text.strip()
        # Detect repeated substrings (hallucination pattern: same token repeated 5+ times)
        if re.search(r"(.{3,}?)\1{4,}", text):
            logger.warning(f"Detected hallucinated translation output, discarding: {text[:80]}...")
            return None
        # If translation is unreasonably long compared to input (5x+), likely garbage
        if len(text) > max(len(source_text) * 5, 500):
            logger.warning(f"Translation output suspiciously long ({len(text)} chars), discarding.")
            return None
        return text

    def translate(
        self,
        text: str,
        source_lang: str,
        context: Optional[str] = None,
        target_lang: Optional[str] = None,
    ) -> Optional[str]:
        """
        Translates text from source_lang to target_lang (or opposite EN<->ES default).
        Returns None on failure, missing pair, hallucination, or if source == target.
        """
        if not self._languages_loaded or not text or not text.strip():
            return None

        src = normalize_lang_code(source_lang)
        tgt = (
            normalize_lang_code(target_lang)
            if target_lang
            else ("es" if src == "en" else "en")
        )
        if not src or not tgt or src == tgt:
            return None

        with self._lock:
            try:
                translator_obj = self._get_pair_translator_locked(src, tgt)
                if translator_obj is None:
                    return None

                if isinstance(translator_obj, tuple):
                    mid = translator_obj[0].translate(text)
                    raw_result = translator_obj[1].translate(mid) if mid else None
                else:
                    raw_result = translator_obj.translate(text)

                return self._sanitize_output(raw_result, text) if raw_result else None
            except Exception as e:
                logger.warning(f"Translation error ({src}->{tgt}): {e}")
        return None


class TurnAccumulator:
    """
    Accumulates speech fragments per speaker turn, sanitizes Whisper repetition
    glitches, stitches fragments across dramatic pauses, and runs translation
    asynchronously on a dedicated background worker thread with draft coalescing.

    Supports both configurable Dual-Pane language pairs and Universal Single-Column
    multilingual routing.
    """

    _ROMANCE_FALLBACK = {"pt", "ca", "gl", "it"}

    def __init__(
        self,
        translator: BaseTranslator,
        on_turn_updated: Callable[[str, str, str], None],
        on_turn_finalized: Callable[[str, str, str], None],
        silence_timeout_s: float = 2.8,
        open_extension_s: float = 3.2,
        reopen_window_s: float = 8.0,
        on_turn_reopened: Optional[Callable[[str, str, str], None]] = None,
        max_context_chars: int = 2500,
        pair_langs: Tuple[str, str] = ("en", "es"),
        single_target_lang: Optional[str] = None,
        view_mode: str = "split",
    ):
        self.translator = translator
        self.on_turn_updated = on_turn_updated
        self.on_turn_finalized = on_turn_finalized
        self.on_turn_reopened = on_turn_reopened
        self.silence_timeout_s = silence_timeout_s
        self.open_extension_s = open_extension_s
        self.reopen_window_s = reopen_window_s
        self.max_context_chars = max_context_chars

        left = normalize_lang_code(pair_langs[0]) or "en"
        right = normalize_lang_code(pair_langs[1]) or "es"
        self.pair_langs: Tuple[str, str] = (left, right)
        self.single_target_lang: Optional[str] = (
            normalize_lang_code(single_target_lang) if single_target_lang else None
        )
        self.view_mode: str = view_mode if view_mode in ("split", "single") else "split"

        self.sanitizer = TranscriptSanitizer()

        self.current_speaker: Optional[str] = None
        self.current_chunks: List[str] = []
        self.current_text: str = ""
        self.last_fragment_time: float = 0.0

        # Recently sealed turn state for dramatic-pause reopening
        self._last_finalized_speaker: Optional[str] = None
        self._last_finalized_text: str = ""
        self._last_finalized_chunks: List[str] = []
        self._last_finalized_time: float = 0.0
        self._last_finalized_was_open: bool = False

        # Rolling clean context buffer across turns (ready for context-aware backends)
        self._context_history: Deque[Tuple[str, str]] = deque()
        self._context_chars: int = 0

        # Translation caches (generation-checked under lock)
        self._sentence_cache: Dict[Tuple[str, str, str], str] = {}
        self._last_translation_key: Optional[Tuple[str, str, str]] = None
        self._last_translation_value: Optional[str] = None

        self._lock = threading.Lock()
        self._cond = threading.Condition(self._lock)
        self._timer: Optional[threading.Timer] = None

        # Async worker state
        self._finalize_queue: Deque[Tuple[str, str, int]] = deque()
        self._pending_draft: Optional[Tuple[str, str, bool, int]] = None
        self._active_work: bool = False
        self._generation: int = 0
        self._stop_event = threading.Event()

        self._worker_thread = threading.Thread(
            target=self._worker_loop, daemon=True, name="TranslationWorker"
        )
        self._worker_thread.start()

    def update_language_config(
        self,
        pair_langs: Tuple[str, str],
        single_target_lang: Optional[str],
        view_mode: str,
    ):
        """Updates routing/target languages at runtime when Settings are saved."""
        with self._lock:
            left = normalize_lang_code(pair_langs[0]) or "en"
            right = normalize_lang_code(pair_langs[1]) or "es"
            self.pair_langs = (left, right)
            self.single_target_lang = (
                normalize_lang_code(single_target_lang) if single_target_lang else None
            )
            self.view_mode = view_mode if view_mode in ("split", "single") else "split"
            self._last_translation_key = None
            self._last_translation_value = None

    def _resolve_language_locked(self, clean_chunk: str, language: str) -> Optional[str]:
        """Resolves Whisper language code safely for single or configurable dual-pane mode."""
        raw = normalize_lang_code(language) or self.pair_langs[0]

        if self.view_mode == "single":
            if (
                len(clean_chunk) <= 1
                and ord(clean_chunk[0]) < 0x3000
                and clean_chunk.lower() not in {"i", "a", "y", "o", "u", "e"}
            ):
                return None
            return raw

        left_lang, right_lang = self.pair_langs
        if raw == left_lang or raw == right_lang:
            return raw

        # Tiny non-pair hallucination fragments like "[PT] A." should be ignored
        alnum_only = re.sub(r"[\W_]+", "", clean_chunk, flags=re.UNICODE)
        has_cjk = any(ord(ch) >= 0x3000 for ch in clean_chunk)
        if not has_cjk and (len(clean_chunk) <= 2 or len(alnum_only) <= 1):
            return None

        # Short stray misdetections during an active turn stay on the active speaker
        if self.current_speaker is not None and len(clean_chunk.split()) <= 4:
            return self.current_speaker

        if raw in self._ROMANCE_FALLBACK and "es" in self.pair_langs:
            return "es"
        return left_lang

    def _get_target_lang_locked(self, source_lang: str) -> Optional[str]:
        """Determines target translation language for source_lang, or None if no translation needed."""
        if self.view_mode == "single":
            tgt = self.single_target_lang or ("es" if source_lang == "en" else "en")
            return None if tgt == source_lang else tgt

        left_lang, right_lang = self.pair_langs
        if source_lang == left_lang:
            return None if right_lang == source_lang else right_lang
        if source_lang == right_lang:
            return None if left_lang == source_lang else left_lang
        return None if right_lang == source_lang else right_lang

    def push_chunk(self, chunk: str, language: str):
        """
        Sanitizes a transcribed fragment, updates/stitches the active turn,
        and schedules background translation without blocking the caller.
        """
        clean_chunk = self.sanitizer.sanitize(chunk)
        if not clean_chunk:
            return

        with self._lock:
            if self._stop_event.is_set():
                return

            lang = self._resolve_language_locked(clean_chunk, language)
            if lang is None:
                return

            now = time.time()
            is_reopen = False

            if (
                self.current_speaker is None
                and self._last_finalized_speaker == lang
                and (now - self._last_finalized_time) <= self.reopen_window_s
                and len(self._last_finalized_text) < 600
                and (
                    self._last_finalized_was_open
                    or looks_like_continuation(clean_chunk, lang)
                )
            ):
                # Reopen recently finalized turn across a long dramatic pause
                self.current_speaker = lang
                self.current_chunks = list(self._last_finalized_chunks) + [clean_chunk]
                self.current_text = stitch_fragments(
                    self._last_finalized_text, clean_chunk, lang
                )
                self._pop_matching_context_locked(
                    self._last_finalized_speaker, self._last_finalized_text
                )
                self._clear_last_finalized_locked()
                is_reopen = True
            else:
                if self.current_speaker is not None and self.current_speaker != lang:
                    # Speaker changed -> finalize previous turn and prevent cross-speaker reopen
                    self._enqueue_finalize_locked()
                    self._clear_last_finalized_locked()

                if self.current_speaker is None:
                    self._clear_last_finalized_locked()
                    self.current_speaker = lang
                    self.current_chunks = [clean_chunk]
                    self.current_text = clean_chunk
                else:
                    self.current_chunks.append(clean_chunk)
                    self.current_text = stitch_fragments(
                        self.current_text, clean_chunk, lang
                    )

            self.last_fragment_time = now

            # Preserve reopen flag if coalescing over an unconsumed reopen draft
            if (
                not is_reopen
                and self._pending_draft is not None
                and self._pending_draft[0] == self.current_speaker
                and self._pending_draft[2]
                and self._pending_draft[3] == self._generation
            ):
                is_reopen = True

            self._pending_draft = (
                self.current_speaker,
                self.current_text,
                is_reopen,
                self._generation,
            )
            self._cond.notify_all()

            self._reset_timer_locked(self.silence_timeout_s, self._on_silence_timeout)

    def _reset_timer_locked(self, delay_s: float, callback: Callable[[], None]):
        if self._timer:
            self._timer.cancel()
        self._timer = threading.Timer(delay_s, callback)
        self._timer.daemon = True
        self._timer.start()

    def _clear_last_finalized_locked(self):
        self._last_finalized_speaker = None
        self._last_finalized_text = ""
        self._last_finalized_chunks = []
        self._last_finalized_time = 0.0
        self._last_finalized_was_open = False

    def _append_context_locked(self, speaker: str, text: str):
        if not text:
            return
        self._context_history.append((speaker, text))
        self._context_chars += len(text)
        while len(self._context_history) > 1 and self._context_chars > self.max_context_chars:
            _, removed = self._context_history.popleft()
            self._context_chars -= len(removed)

    def _pop_matching_context_locked(self, speaker: Optional[str], text: str):
        if (
            self._context_history
            and self._context_history[-1][0] == speaker
            and self._context_history[-1][1] == text
        ):
            _, removed = self._context_history.pop()
            self._context_chars = max(0, self._context_chars - len(removed))

    def get_recent_context(self) -> str:
        """Returns clean recent conversation history bounded to max_context_chars."""
        with self._lock:
            return "\n".join(
                f"[{spk.upper()}] {txt}" for spk, txt in self._context_history
            )

    def _on_silence_timeout(self):
        """Extends timeout once if sentence is still open; otherwise finalizes."""
        with self._lock:
            if not self.current_chunks or self._stop_event.is_set():
                return
            if has_open_ending(self.current_text, self.current_speaker or self.pair_langs[0]):
                self._reset_timer_locked(self.open_extension_s, self._force_finalize)
            else:
                self._enqueue_finalize_locked()

    def _force_finalize(self):
        """Forces finalization after extended silence timeout."""
        with self._lock:
            if not self._stop_event.is_set():
                self._enqueue_finalize_locked()

    def _enqueue_finalize_locked(self):
        """Snapshots and enqueues the current turn for final translation."""
        if not self.current_chunks:
            return

        speaker = self.current_speaker or self.pair_langs[0]
        full_text = self.current_text

        self._last_finalized_speaker = speaker
        self._last_finalized_text = full_text
        self._last_finalized_chunks = list(self.current_chunks)
        self._last_finalized_time = time.time()
        self._last_finalized_was_open = has_open_ending(full_text, speaker)

        self._append_context_locked(speaker, full_text)

        self._pending_draft = None
        self._finalize_queue.append((speaker, full_text, self._generation))
        self._cond.notify_all()

        self.current_chunks = []
        self.current_text = ""
        self.current_speaker = None
        if self._timer:
            self._timer.cancel()
            self._timer = None

    def _call_translator(
        self,
        text: str,
        lang: str,
        target_lang: str,
        context: Optional[str],
    ) -> Optional[str]:
        """Calls translator.translate supporting both 2/3-arg and 4-arg implementations."""
        try:
            return self.translator.translate(
                text, lang, context=context, target_lang=target_lang
            )
        except TypeError:
            return self.translator.translate(text, lang, context=context)

    def _translate_with_cache(
        self,
        text: str,
        lang: str,
        target_lang: str,
        context: Optional[str],
        job_gen: int,
    ) -> Optional[str]:
        """
        Translates text using exact-match shortcut and sentence-prefix caching
        (for stateless translators like Argos) so closed sentences aren't re-translated.
        """
        if not text:
            return None

        with self._lock:
            if job_gen != self._generation:
                return None
            if self._last_translation_key == (lang, target_lang, text):
                return self._last_translation_value

        if getattr(self.translator, "supports_context", False):
            result = self._call_translator(text, lang, target_lang, context)
            with self._lock:
                if job_gen == self._generation:
                    self._last_translation_key = (lang, target_lang, text)
                    self._last_translation_value = result
            return result

        stable_sents, active_tail = split_stable_and_active_sentences(
            text, keep_active_sentences=2
        )

        translated_parts: List[str] = []
        for sent in stable_sents:
            cache_key = (lang, target_lang, sent)
            with self._lock:
                if job_gen != self._generation:
                    return None
                cached = self._sentence_cache.get(cache_key)
            if cached is None:
                cached = self._call_translator(sent, lang, target_lang, context)
                if cached:
                    with self._lock:
                        if job_gen == self._generation:
                            if len(self._sentence_cache) >= 200:
                                oldest_key = next(iter(self._sentence_cache))
                                self._sentence_cache.pop(oldest_key, None)
                            self._sentence_cache[cache_key] = cached
            if cached:
                translated_parts.append(cached)

        if active_tail:
            tail_trans = self._call_translator(active_tail, lang, target_lang, context)
            if tail_trans:
                translated_parts.append(tail_trans)

        combined = " ".join(part.strip() for part in translated_parts if part and part.strip())
        final_result = combined if combined else None
        with self._lock:
            if job_gen == self._generation:
                self._last_translation_key = (lang, target_lang, text)
                self._last_translation_value = final_result
        return final_result

    def _worker_loop(self):
        """Dedicated background worker consuming finalize and coalesced draft jobs."""
        while True:
            with self._lock:
                while (
                    not self._stop_event.is_set()
                    and not self._finalize_queue
                    and self._pending_draft is None
                ):
                    self._cond.wait()

                if self._stop_event.is_set():
                    break

                if self._finalize_queue:
                    speaker, full_text, job_gen = self._finalize_queue.popleft()
                    job_kind = "finalize"
                else:
                    speaker, full_text, is_reopen, job_gen = self._pending_draft
                    self._pending_draft = None
                    job_kind = "reopen" if is_reopen else "draft"

                self._active_work = True
                if job_gen != self._generation:
                    self._active_work = False
                    self._cond.notify_all()
                    continue

                target_lang = self._get_target_lang_locked(speaker)
                if target_lang is None:
                    self._active_work = False
                    self._cond.notify_all()
                    continue

                context_snapshot = "\n".join(
                    f"[{spk.upper()}] {txt}"
                    for spk, txt in self._context_history
                    if not (job_kind == "finalize" and spk == speaker and txt == full_text)
                )

            translated = ""
            try:
                res = self._translate_with_cache(
                    full_text, speaker, target_lang, context_snapshot or None, job_gen
                )
                translated = res or ""
            except Exception as e:
                logger.warning(f"Translation worker error: {e}")

            with self._lock:
                valid = (job_gen == self._generation) and (not self._stop_event.is_set())

            if valid:
                try:
                    if job_kind == "finalize":
                        self.on_turn_finalized(speaker, full_text, translated)
                    elif job_kind == "reopen" and self.on_turn_reopened is not None:
                        self.on_turn_reopened(speaker, full_text, translated)
                    else:
                        self.on_turn_updated(speaker, full_text, translated)
                except Exception as e:
                    logger.warning(f"Error in translation callback ({job_kind}): {e}")

            with self._lock:
                self._active_work = False
                self._cond.notify_all()

    def wait_idle(self, timeout: float = 5.0) -> bool:
        """Waits until all pending finalize/draft jobs finish. Returns False on timeout."""
        deadline = time.monotonic() + timeout
        with self._lock:
            while (
                self._finalize_queue
                or self._pending_draft is not None
                or self._active_work
            ):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                self._cond.wait(timeout=remaining)
            return True

    def flush(self):
        """Forces finalization of the active turn and waits briefly for completion."""
        with self._lock:
            if not self._stop_event.is_set():
                self._enqueue_finalize_locked()
        self.wait_idle(timeout=2.0)

    def clear(self):
        """Clears all accumulated, cached, and pending state without emitting callbacks."""
        with self._lock:
            self._generation += 1
            if self._timer:
                self._timer.cancel()
                self._timer = None
            self.current_chunks = []
            self.current_text = ""
            self.current_speaker = None
            self._clear_last_finalized_locked()
            self._finalize_queue.clear()
            self._pending_draft = None
            self._context_history.clear()
            self._context_chars = 0
            self._sentence_cache.clear()
            self._last_translation_key = None
            self._last_translation_value = None
            self.sanitizer.clear()
            self._cond.notify_all()

    def shutdown(self):
        """Stops the background worker thread cleanly."""
        with self._lock:
            self._generation += 1
            if self._timer:
                self._timer.cancel()
                self._timer = None
            self._finalize_queue.clear()
            self._pending_draft = None
            self._stop_event.set()
            self._cond.notify_all()
        if (
            self._worker_thread.is_alive()
            and threading.current_thread() is not self._worker_thread
        ):
            self._worker_thread.join(timeout=2.0)
