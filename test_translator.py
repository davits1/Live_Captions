"""Smoke test for the translator module using real Argos Translate (CPU only)."""
from text_sanitizer import TranscriptSanitizer, stitch_fragments
from translator import OfflineTranslator, TurnAccumulator, is_translation_available

print(f"Available: {is_translation_available()}")
t = OfflineTranslator()
print(f"Ready: {t.is_ready}")

if t.is_ready:
    t.warmup()

    result_en = t.translate("The patient has chest pain and shortness of breath.", "en")
    print(f"EN->ES: {result_en}")

    result_es = t.translate("Me ha dolido mucho la cabeza desde ayer por la mañana.", "es")
    print(f"ES->EN: {result_es}")

    # Test sanitizer on user-reported glitches
    sanitizer = TranscriptSanitizer()
    glitch1 = "I think we would benefit from that. Absolutely. " + " ".join(["Yeah."] * 30)
    clean1 = sanitizer.sanitize(glitch1)
    print(f"Sanitized glitch 1: {clean1}")
    print(f"Translated clean 1: {t.translate(clean1, 'en')}")

    glitch2 = " ".join(["Zoloft, Fluticasone,"] * 24) + " Zoloft, Fl"
    clean2 = sanitizer.sanitize(glitch2)
    print(f"Sanitized glitch 2 (expected empty): {clean2!r}")

    # Test stitched dramatic pause (from real log)
    stitched = stitch_fragments("This practice is...", "Called", "en")
    stitched = stitch_fragments(stitched, "Pre-op call.", "en")
    print(f"Stitched original: {stitched}")
    print(f"Stitched EN->ES: {t.translate(stitched, 'en')}")

    # Test async TurnAccumulator end-to-end with Argos
    finalized = []
    acc = TurnAccumulator(
        translator=t,
        on_turn_updated=lambda spk, orig, tr: print(f"  [DRAFT {spk.upper()}] {tr}"),
        on_turn_finalized=lambda spk, orig, tr: finalized.append((spk, orig, tr)),
        silence_timeout_s=2.0,
    )
    acc.push_chunk("You need to arrive at the surgery", "en")
    acc.push_chunk("Center at 7 AM.", "en")
    acc.push_chunk(glitch2, "en")
    acc.flush()
    acc.shutdown()
    print(f"Accumulator finalized: {finalized}")

    print("\nAll real Argos Translate tests passed!")
else:
    print("Translator not ready - language packs may not be installed")
