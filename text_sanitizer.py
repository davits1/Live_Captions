"""
Transcript Sanitization & Smart Fragment Stitching Module.
Filters Whisper repetition/prompt-bleed glitches before translation and
reconstructs fragmented speech across "dramatic pauses" so sentence-based
translators (e.g. Argos Translate / Opus-MT) preserve full grammatical context.
"""
import re
import zlib
from dataclasses import dataclass
from typing import List, Optional, Tuple

from languages import NO_SPACE_CJK, normalize_lang_code


# Unicode-aware word token pattern (keeps internal apostrophes/hyphens like "I'm", "pre-op")
_WORD_TOKEN_RE = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*", re.UNICODE)
_HAS_ALNUM_RE = re.compile(r"[^\W_]", re.UNICODE)
_PUNCT_ONLY_SINGLE = {"i", "a", "y", "o", "u", "e"}

# Common abbreviations that should NOT trigger sentence splitting
_ABBREVIATIONS = {
    "dr", "dra", "mr", "mrs", "ms", "sr", "sra", "srta",
    "prof", "vs", "etc", "mg", "mcg", "ml", "st", "no",
}

# Dangling endings indicating an incomplete sentence (EN / ES)
_DANGLING_WORDS_EN = {
    "and", "but", "or", "because", "with", "without", "that", "which", "if",
    "so", "to", "for", "at", "in", "on", "of", "from", "about", "the", "a",
    "an", "is", "are", "was", "were", "will", "would", "should", "can",
    "could", "have", "has", "my", "your", "his", "her", "their", "this",
    "these", "into", "onto", "than", "as",
}
_DANGLING_WORDS_ES = {
    "y", "e", "pero", "o", "u", "porque", "con", "sin", "que", "si",
    "entonces", "para", "por", "de", "del", "a", "al", "en", "el", "la",
    "los", "las", "un", "una", "es", "son", "fue", "está", "esta", "están",
    "estan", "mi", "tu", "su", "este", "como", "sobre", "entre",
}

# Tight continuation starters (even when Whisper placed a period before a pause)
_CONTINUATION_STARTERS_EN = {
    "to", "for", "with", "without", "because", "called", "named", "which",
    "that", "into", "onto", "from", "about", "especially", "including",
    "at", "in", "on", "of",
}
_CONTINUATION_STARTERS_ES = {
    "para", "con", "sin", "porque", "llamado", "llamada", "llamados",
    "llamadas", "que", "donde", "cuando", "especialmente", "incluyendo",
    "en", "de", "del", "al", "hacia",
}


@dataclass
class _WordToken:
    norm: str
    raw: str
    start: int
    end: int


def _tokenize_words(text: str) -> List[_WordToken]:
    return [
        _WordToken(
            norm=m.group(0).lower(),
            raw=m.group(0),
            start=m.start(),
            end=m.end(),
        )
        for m in _WORD_TOKEN_RE.finditer(text)
    ]


class TranscriptSanitizer:
    """
    Cleans Whisper repetition/looping glitches before text enters the translator
    or context buffer. Preserves valid prefixes when a loop occurs at the tail,
    and discards pure hallucinations / prompt-bleed loops.
    """

    def __init__(self, max_short_repeats: int = 3):
        self.max_short_repeats = max_short_repeats
        self._last_short_norm: Optional[str] = None
        self._short_repeat_count: int = 0

    def clear(self):
        """Resets cross-chunk duplicate tracking state."""
        self._last_short_norm = None
        self._short_repeat_count = 0

    def sanitize(self, text: str) -> str:
        """
        Sanitizes a transcribed fragment.
        Returns cleaned text, or "" if the fragment is a glitch/hallucination.
        """
        if not text:
            return ""

        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned or not _HAS_ALNUM_RE.search(cleaned):
            return ""

        # Collapse elongated character glitches
        cleaned = re.sub(r"\.{4,}", "...", cleaned)
        cleaned = re.sub(r"([^\s.])\1{4,}", r"\1\1", cleaned)

        # Iteratively detect and remove/collapse consecutive n-gram loops
        for _ in range(5):
            new_cleaned, changed, is_pure_loop = self._strip_one_ngram_loop(cleaned)
            if is_pure_loop:
                return ""
            cleaned = new_cleaned
            if not changed:
                break

        # Clean stray punctuation/whitespace left after stripping loops
        cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
        cleaned = re.sub(r"\s{2,}", " ", cleaned)
        cleaned = re.sub(r"^[,;:\-—\s]+", "", cleaned)
        cleaned = re.sub(r"[,;:\s]+$", "", cleaned).strip()

        if not cleaned or not _HAS_ALNUM_RE.search(cleaned):
            return ""

        words = _tokenize_words(cleaned)
        if not words:
            return ""

        if (
            len(cleaned) <= 1
            and cleaned.lower() not in _PUNCT_ONLY_SINGLE
            and not cleaned.isdigit()
            and ord(cleaned[0]) < 0x3000
        ):
            return ""

        # Entropy / compression safety net for irregular alternating hallucinations
        if len(cleaned) >= 60 and len(words) >= 12:
            unique_ratio = len({w.norm for w in words}) / len(words)
            raw_bytes = cleaned.lower().encode("utf-8")
            compressed = zlib.compress(raw_bytes)
            zlib_ratio = len(raw_bytes) / max(1, len(compressed))
            if unique_ratio < 0.28 or zlib_ratio > 2.5:
                return ""

        # Cross-chunk consecutive short-duplicate suppression
        if len(words) <= 4:
            short_norm = " ".join(w.norm for w in words)
            if short_norm == self._last_short_norm:
                self._short_repeat_count += 1
                if self._short_repeat_count >= self.max_short_repeats:
                    return ""
            else:
                self._last_short_norm = short_norm
                self._short_repeat_count = 1
        else:
            self._last_short_norm = None
            self._short_repeat_count = 0

        return cleaned

    def _strip_one_ngram_loop(self, text: str) -> Tuple[str, bool, bool]:
        """
        Scans for the first consecutive repeating n-gram (n=1..8).
        Returns (updated_text, changed, is_pure_loop).
        """
        tokens = _tokenize_words(text)
        total = len(tokens)
        if total < 4:
            return text, False, False

        for n in range(1, 9):
            min_reps = 4 if n == 1 else 3
            if total < n * min_reps:
                continue

            i = 0
            while i <= total - n * min_reps:
                pattern = [tokens[i + k].norm for k in range(n)]
                reps = 1
                pos = i + n
                while pos + n <= total:
                    if all(tokens[pos + k].norm == pattern[k] for k in range(n)):
                        reps += 1
                        pos += n
                    else:
                        break

                if reps < min_reps:
                    i += 1
                    continue

                loop_end_tok = i + reps * n

                # Include partial/truncated repeat tail right at the end of the text
                rem = total - loop_end_tok
                if 0 < rem <= n:
                    full_prefix_match = all(
                        tokens[loop_end_tok + k].norm == pattern[k]
                        for k in range(rem - 1)
                    )
                    last_partial_match = pattern[rem - 1].startswith(
                        tokens[loop_end_tok + rem - 1].norm
                    )
                    if full_prefix_match and last_partial_match:
                        loop_end_tok = total

                prefix_tokens = i
                suffix_tokens = total - loop_end_tok
                other_tokens = prefix_tokens + suffix_tokens

                if other_tokens == 0:
                    return "", True, True

                # Determine character boundaries for the loop region
                loop_char_start = tokens[i].start
                last_tok_end = tokens[loop_end_tok - 1].end
                # Extend through immediate punctuation after the last loop token
                tail_match = re.match(r"[.,!?;:…]*", text[last_tok_end:])
                loop_char_end = last_tok_end + (tail_match.end() if tail_match else 0)

                if n == 1 and other_tokens >= 2:
                    # Preserve 1 natural occurrence + its immediate trailing punctuation
                    first_end = tokens[i].end
                    first_punct = re.match(r"[.,!?;:…]*", text[first_end:])
                    keep_end = first_end + (first_punct.end() if first_punct else 0)
                    updated = (text[:keep_end] + " " + text[loop_char_end:]).strip()
                    return updated, True, False

                # Strip the entire loop span, cleaning any dangling separator before it
                before = text[:loop_char_start].rstrip()
                after = text[loop_char_end:].lstrip()
                if not after:
                    before = re.sub(r"[,;:\-—]+$", "", before).rstrip()
                elif before.endswith((",", ";", ":")) and after.startswith((",", ";", ".")):
                    before = before[:-1].rstrip()

                updated = f"{before} {after}".strip()
                return updated, True, False

        return text, False, False


def has_open_ending(text: str, lang: str = "en") -> bool:
    """
    Returns True if text appears syntactically incomplete (dramatic pause),
    meaning the speaker is likely to continue the same sentence.
    """
    stripped = text.rstrip()
    if not stripped:
        return False

    # Ellipsis, commas, colons, semicolons, dashes indicate open thought
    if stripped.endswith(("...", "..", "…", ",", "、", ";", ":", "-", "—")):
        return True

    # Strip optional closing quotes/parentheses to inspect terminal punctuation
    core = stripped.rstrip("\"'”’」』）】)]")
    if not core:
        return False

    # No terminal punctuation at all -> likely incomplete clause
    if core[-1] not in ".?!。？！":
        return True

    norm_lang = normalize_lang_code(lang)
    if norm_lang not in ("en", "es"):
        return False

    # If it ends with '.' (or '...'), check if the final word is a dangling function word
    without_punct = re.sub(r"[.…]+$", "", core).strip()
    tokens = _tokenize_words(without_punct)
    if not tokens:
        return False

    dangling_set = _DANGLING_WORDS_ES if norm_lang == "es" else _DANGLING_WORDS_EN
    return tokens[-1].norm in dangling_set


def looks_like_continuation(next_chunk: str, lang: str = "en") -> bool:
    """
    Returns True if next_chunk looks like a syntactic continuation of a previous
    clause (e.g., starts lowercase, or starts with a tight continuation word).
    """
    stripped = next_chunk.lstrip()
    if not stripped:
        return False

    if stripped[0].islower():
        return True

    norm_lang = normalize_lang_code(lang)
    if norm_lang not in ("en", "es"):
        return False

    if stripped.startswith(("¿", "¡")) or stripped.endswith(("?", "!")):
        return False

    tokens = _tokenize_words(stripped)
    if not tokens:
        return False

    starters = (
        _CONTINUATION_STARTERS_ES
        if norm_lang == "es"
        else _CONTINUATION_STARTERS_EN
    )
    return tokens[0].norm in starters


def _maybe_lowercase_start(chunk: str) -> str:
    """
    Lowercases an artificial sentence-start capital from Whisper when stitching
    across a pause, preserving 'I', contractions like "I'm", and acronyms.
    """
    stripped = chunk.lstrip()
    if not stripped:
        return ""
    if stripped[0] in "¿¡" or not stripped[0].isupper():
        return stripped

    tokens = _tokenize_words(stripped)
    if tokens:
        first_word = tokens[0].raw
        if first_word == "I" or first_word.startswith(("I'", "I’")):
            return stripped
        if len(first_word) >= 2 and first_word.isupper():
            return stripped

    return stripped[0].lower() + stripped[1:]


def _last_sentence_word_count(text: str) -> int:
    """Returns word count of the trailing sentence/clause in text."""
    parts = re.split(r"[.!?]+\s+", text.strip())
    tail = parts[-1] if parts else text
    return len(_tokenize_words(tail))


def stitch_fragments(prev_text: str, next_chunk: str, lang: str = "en") -> str:
    """
    Stitches two consecutive chunks from the same speaker, removing artificial
    pause boundaries ('...' or spurious periods/capitals) when appropriate so
    sentence-splitting translators receive a coherent clause.
    """
    prev = prev_text.rstrip()
    nxt = next_chunk.strip()
    if not prev:
        return nxt
    if not nxt:
        return prev

    norm_lang = normalize_lang_code(lang)
    sep = "" if norm_lang in NO_SPACE_CJK else " "

    # Case 1: previous fragment trails off with ellipsis
    if prev.endswith(("...", "..", "…")):
        base = re.sub(r"(?:\.{2,}|…)$", "", prev).rstrip()
        return f"{base}{sep}{_maybe_lowercase_start(nxt)}".strip()

    # Case 2: previous fragment has open punctuation or no terminal punctuation
    core = prev.rstrip("\"'”’」』）】)]")
    if prev.endswith((",", "、", ";", ":", "-", "—")) or (core and core[-1] not in ".?!。？！"):
        return f"{prev}{sep}{_maybe_lowercase_start(nxt)}".strip()

    # Case 3: short previous clause ending with a single '.' followed by tight continuation
    if (
        prev.endswith(".")
        and not prev.endswith("..")
        and _last_sentence_word_count(prev) <= 6
        and looks_like_continuation(nxt, lang)
    ):
        base = prev[:-1].rstrip()
        return f"{base}{sep}{_maybe_lowercase_start(nxt)}".strip()

    # Case 4: normal sentence boundary
    if norm_lang in NO_SPACE_CJK and prev.endswith(("。", "？", "！")):
        return f"{prev}{nxt}".strip()
    return f"{prev} {nxt}".strip()


def split_stable_and_active_sentences(
    text: str, keep_active_sentences: int = 2, min_active_chars: int = 180
) -> Tuple[List[str], str]:
    """
    Splits a multi-sentence turn on unambiguous sentence boundaries while keeping
    the trailing active sentences (and at least ~min_active_chars) together for
    live translation. Returns (stable_prefix_sentences, active_tail).
    """
    cleaned = text.strip()
    if not cleaned:
        return [], ""

    split_points: List[int] = []
    for match in re.finditer(r"([.!?])\s+(?=[A-ZÁÉÍÓÚÜÑ¿¡])|([。！？])\s*(?=\S)", cleaned):
        if match.group(1):
            punct_idx = match.start(1)
            punct_char = match.group(1)
        else:
            punct_idx = match.start(2)
            punct_char = match.group(2)

        if punct_char == ".":
            # Skip ellipses ('..', '...')
            if punct_idx > 0 and cleaned[punct_idx - 1] == ".":
                continue

            # Check preceding token for common abbreviations or single-letter initials
            prefix = cleaned[:punct_idx]
            word_match = re.search(r"([^\W_]+)$", prefix, re.UNICODE)
            if word_match:
                prev_word = word_match.group(1)
                if prev_word.lower() in _ABBREVIATIONS:
                    continue
                # Skip dotted abbreviations like "e.g." or "U.S."
                before_word_idx = word_match.start(1)
                if before_word_idx > 0 and prefix[before_word_idx - 1] == ".":
                    continue

        split_points.append(match.end())

    if not split_points:
        return [], cleaned

    sentences: List[str] = []
    start = 0
    for idx in split_points:
        part = cleaned[start:idx].strip()
        if part:
            sentences.append(part)
        start = idx
    tail = cleaned[start:].strip()
    if tail:
        sentences.append(tail)

    if len(sentences) < keep_active_sentences + 1:
        return [], cleaned

    split_idx = len(sentences) - keep_active_sentences
    while split_idx > 0 and len(" ".join(sentences[split_idx:])) < min_active_chars:
        split_idx -= 1

    if split_idx <= 0:
        return [], cleaned

    return sentences[:split_idx], " ".join(sentences[split_idx:])
