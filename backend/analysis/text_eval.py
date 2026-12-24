from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Any

# Map Indic script decimal digits to ASCII 0-9
_INDIC_DIGIT_TABLES: list[tuple[int, int]] = [
    (0x0966, 0x096F),  # Devanagari
    (0x09E6, 0x09EF),  # Bengali
    (0x0A66, 0x0A6F),  # Gurmukhi
    (0x0AE6, 0x0AEF),  # Gujarati
    (0x0B66, 0x0B6F),  # Odia
    (0x0BE6, 0x0BEF),  # Tamil
    (0x0C66, 0x0C6F),  # Telugu
    (0x0CE6, 0x0CEF),  # Kannada
    (0x0D66, 0x0D6F),  # Malayalam
]
_DIGIT_TRANS: dict[int, str] = {
    cp: str(cp - start) for start, end in _INDIC_DIGIT_TABLES for cp in range(start, end + 1)
}

_VALID_TAGS_RE = re.compile(
    r"</?(?:happy|sad|angry|fear|confused|lust|whisper|shout)>|\[(?:LAUGH|CRY|SIGH|COUGH)\]",
    re.IGNORECASE,
)
_ANY_TAG_RE = re.compile(r"</?([a-zA-Z_]+)>|\[([A-Za-z_/-]+)\]")


def _strip_punctuation_unicode(text: str) -> str:
    """Keep letters (L), combining marks (M, vital for Indic matras/virama), numbers (N), spaces, '@', '.'."""
    out: list[str] = []
    for ch in text:
        if ch in {"@", "."} or ch.isspace():
            out.append(ch)
            continue
        cat = unicodedata.category(ch)
        if cat[0] in {"L", "M", "N"}:
            out.append(ch)
        else:
            out.append(" ")
    return "".join(out)


def strip_tts_control_tags(text: str) -> str:
    """Remove valid bulbul:v4-pro tags so they are not penalized in WER/CER."""
    return re.sub(r"\s+", " ", _VALID_TAGS_RE.sub(" ", text)).strip()


def detect_script_profile(text: str) -> dict[str, bool]:
    return {
        "has_latin": any("a" <= ch.lower() <= "z" for ch in text),
        "has_devanagari": any("\u0900" <= ch <= "\u097f" for ch in text),
        "has_other_indic": any(
            ("\u0980" <= ch <= "\u0dff") for ch in text
        ),
    }


def normalize_text(text: str, *, strip_control_tags: bool = True) -> str:
    """Unicode NFC + Indic digit folding + lowercase + punctuation cleanup."""
    s = unicodedata.normalize("NFC", text or "")
    if strip_control_tags:
        s = strip_tts_control_tags(s)
    s = s.translate(_DIGIT_TRANS)
    s = s.replace("₹", " ").replace("—", " ").replace("–", " ")
    s = s.lower()
    # Keep letters, Indic combining marks, digits, whitespace, '@', '.' (for UPI IDs / decimals)
    s = _strip_punctuation_unicode(s)
    # Strip trailing/isolated dots not between word/digit/mark chars
    s = re.sub(r"(?<![^\s@.])\.(?![^\s@.])|(?<=[\s])\.|\.(?=[\s]|$)|^\.", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _compact_alnum(text: str) -> str:
    s = unicodedata.normalize("NFC", text or "").translate(_DIGIT_TRANS).lower()
    return re.sub(r"[^a-z0-9\u0900-\u0dff@.]", "", s)


def _levenshtein(seq_a: list[str] | str, seq_b: list[str] | str) -> int:
    len_a, len_b = len(seq_a), len(seq_b)
    if len_a == 0:
        return len_b
    if len_b == 0:
        return len_a

    prev = list(range(len_b + 1))
    for i in range(1, len_a + 1):
        curr = [i] + [0] * len_b
        a_item = seq_a[i - 1]
        for j in range(1, len_b + 1):
            cost = 0 if a_item == seq_b[j - 1] else 1
            curr[j] = min(
                prev[j] + 1,      # delete
                curr[j - 1] + 1,  # insert
                prev[j - 1] + cost,  # substitute
            )
        prev = curr
    return prev[len_b]


def compute_word_diff(reference_tokens: list[str], hypothesis_tokens: list[str]) -> list[dict[str, str]]:
    matcher = difflib.SequenceMatcher(a=reference_tokens, b=hypothesis_tokens)
    diff: list[dict[str, str]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        diff.append(
            {
                "op": tag,  # equal | insert | delete | replace
                "ref": " ".join(reference_tokens[i1:i2]),
                "hyp": " ".join(hypothesis_tokens[j1:j2]),
            }
        )
    return diff


def detect_leaked_tags(reference_text: str, transcript: str) -> list[str]:
    """Detect if control tags in reference were literally spoken aloud in STT transcript."""
    leaked: list[str] = []
    hyp_norm = normalize_text(transcript, strip_control_tags=False)
    hyp_words = set(hyp_norm.split())
    ref_without_any_tags = re.sub(r"\s+", " ", _ANY_TAG_RE.sub(" ", reference_text)).strip()
    ref_spoken_words = set(normalize_text(ref_without_any_tags, strip_control_tags=False).split())

    for m in _ANY_TAG_RE.finditer(reference_text):
        token = (m.group(1) or m.group(2) or "").lower().strip("/")
        if not token:
            continue
        # Only flag if tag word appears in transcript and wasn't also in normal spoken text
        if token in hyp_words and token not in ref_spoken_words:
            leaked.append(m.group(0))
    return sorted(set(leaked))


def extract_auto_invariants(reference_text: str) -> list[str]:
    """Auto-extract digit-heavy tokens (phone numbers, OTPs, decimals, codes) as fallback invariants."""
    cleaned = strip_tts_control_tags(reference_text).translate(_DIGIT_TRANS)
    found = re.findall(r"\b\d[\d,./:-]*\d\b|\b[A-Z]{4}0[A-Z0-9]{6}\b|\b[\w.]+@[\w.]+\b", cleaned)
    deduped: list[str] = []
    for item in found:
        if item not in deduped:
            deduped.append(item)
    return deduped


_WORD_TO_DIGIT: dict[str, str] = {
    "zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "eleven": "11", "twelve": "12", "thirteen": "13", "fourteen": "14",
    "fifteen": "15", "sixteen": "16", "seventeen": "17", "eighteen": "18", "nineteen": "19",
}
_TENS_WORD: dict[str, int] = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}


_SCALE_WORD: dict[str, int] = {
    "hundred": 100,
    "thousand": 1000,
    "lakh": 100_000,
    "lac": 100_000,
    "crore": 10_000_000,
    "million": 1_000_000,
}
_UNITS_1_TO_9 = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine"}


def _try_parse_scaled_cardinal(toks: list[str], start: int) -> tuple[str, int] | None:
    """Parse an English cardinal phrase that contains a scale word (e.g. 'one thousand two hundred and fifty' -> '1250')."""
    i = start
    total = 0
    current = 0
    saw_scale = False
    saw_any_number = False
    n = len(toks)

    while i < n:
        w = toks[i]
        if w == "and":
            # Only consume 'and' if a number token immediately follows
            if saw_any_number and i + 1 < n and (
                toks[i + 1] in _TENS_WORD
                or (toks[i + 1] in _WORD_TO_DIGIT and toks[i + 1] != "oh")
                or toks[i + 1] in _SCALE_WORD
            ):
                i += 1
                continue
            break
        if w in _TENS_WORD:
            # Stop if a previous standalone number had no scale word yet (digit-by-digit run)
            if saw_any_number and current >= 100:
                pass
            elif saw_any_number and not saw_scale:
                return None
            current += _TENS_WORD[w]
            saw_any_number = True
            i += 1
        elif w in _WORD_TO_DIGIT and w != "oh":
            val = int(_WORD_TO_DIGIT[w])
            # Adjacent single digits without scale (e.g. 'four eight two one') are digit-by-digit, not scaled!
            if saw_any_number and not saw_scale:
                return None
            # Handle trailing single digits after a scaled value? Stop so e.g. 'one hundred two' works cleanly
            if saw_scale and current > 0 and (current % 10 != 0 or val >= 10):
                break
            current += val
            saw_any_number = True
            i += 1
        elif w in _SCALE_WORD:
            scale = _SCALE_WORD[w]
            saw_scale = True
            saw_any_number = True
            if current == 0:
                current = 1
            if scale == 100:
                current *= scale
            else:
                total += current * scale
                current = 0
            i += 1
        else:
            break

    if not saw_scale:
        return None
    return str(total + current), i


def _fold_spoken_tokens(transcript: str) -> str:
    """Fold English spoken numbers/letters (from Saaras verbatim mode) into compact alnum for entity checks."""
    norm = normalize_text(transcript, strip_control_tags=False)
    toks = norm.split()
    out: list[str] = []
    i = 0
    while i < len(toks):
        w = toks[i]
        # Try scaled cardinal phrase first ('one thousand two hundred and fifty' -> '1250')
        if w in _TENS_WORD or (w in _WORD_TO_DIGIT and w != "oh") or w in _SCALE_WORD:
            scaled = _try_parse_scaled_cardinal(toks, i)
            if scaled is not None:
                val_str, next_i = scaled
                out.append(val_str)
                i = next_i
                continue
        if w in _TENS_WORD:
            val = _TENS_WORD[w]
            if i + 1 < len(toks) and toks[i + 1] in _UNITS_1_TO_9:
                val += int(_WORD_TO_DIGIT[toks[i + 1]])
                i += 1
            out.append(str(val))
        elif w in _WORD_TO_DIGIT:
            out.append(_WORD_TO_DIGIT[w])
        elif w == "point" or w == "dot":
            out.append(".")
        elif w == "at":
            out.append("@")
        else:
            out.append(w)
        i += 1
    return "".join(out)


def _check_entity_equivalence(
    ent: str,
    transcript: str,
    hyp_compact: str,
    hyp_digits_only: str,
    hyp_spoken_compact: str,
) -> str | None:
    """Return match reason ('exact' | 'digits' | '12h_time' | 'trailing_zero' | 'spoken_words') or None."""
    ent_norm = ent.translate(_DIGIT_TRANS)
    ent_compact = _compact_alnum(ent_norm)
    ent_digits = re.sub(r"\D", "", ent_norm)

    if ent_compact and ent_compact in hyp_compact:
        return "exact"
    if ent_digits and len(ent_digits) >= 3 and ent_digits in hyp_digits_only:
        return "digits"

    # 24h -> 12h clock equivalence (e.g. "17:45" spoken naturally as "5:45")
    m_time = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", ent_norm.strip())
    if m_time:
        hh = int(m_time.group(1))
        mm = m_time.group(2)
        h12 = hh % 12 or 12
        if re.search(rf"(?<!\d){h12}:{mm}(?!\d)", transcript.translate(_DIGIT_TRANS)):
            return "12h_time"
        # Spoken verbatim time (e.g. "eleven thirty" -> "1130")
        if f"{hh}{mm}" in hyp_spoken_compact or f"{h12}{mm}" in hyp_spoken_compact:
            return "spoken_words"

    # Decimal trailing-zero equivalence (e.g. "145678.50" spoken as "145678.5")
    if re.fullmatch(r"\d+\.\d*0+", ent_norm.strip()):
        trimmed = ent_norm.strip().rstrip("0").rstrip(".")
        trimmed_digits = re.sub(r"\D", "", trimmed)
        if trimmed in hyp_compact or (len(trimmed_digits) >= 4 and trimmed_digits in hyp_digits_only):
            return "trailing_zero"

    # Verbatim spoken-word folding (e.g. "zero zero nine one eight four" -> "009184", "seven b" -> "7b")
    ent_alnum_no_sep = re.sub(r"[^a-z0-9@.]", "", ent_compact)
    if ent_alnum_no_sep and ent_alnum_no_sep in hyp_spoken_compact:
        return "spoken_words"
    ent_alnum_bare = re.sub(r"[^a-z0-9]", "", ent_compact)
    hyp_spoken_bare = re.sub(r"[^a-z0-9]", "", hyp_spoken_compact)
    if len(ent_alnum_bare) >= 4 and ent_alnum_bare in hyp_spoken_bare:
        return "spoken_words"

    return None


def evaluate_roundtrip(
    *,
    reference_text: str,
    transcript: str,
    invariants: list[str] | None = None,
) -> dict[str, Any]:
    """Evaluate STT round-trip transcript against original prompt."""
    ref_norm = normalize_text(reference_text, strip_control_tags=True)
    hyp_norm = normalize_text(transcript, strip_control_tags=False)

    ref_words = ref_norm.split()
    hyp_words = hyp_norm.split()

    wer = round(_levenshtein(ref_words, hyp_words) / max(len(ref_words), 1), 4)
    ref_chars = ref_norm.replace(" ", "")
    hyp_chars = hyp_norm.replace(" ", "")
    cer = round(_levenshtein(ref_chars, hyp_chars) / max(len(ref_chars), 1), 4)

    expected_entities = invariants if invariants is not None else extract_auto_invariants(reference_text)
    hyp_compact = _compact_alnum(transcript)
    hyp_digits_only = re.sub(r"\D", "", transcript.translate(_DIGIT_TRANS))
    hyp_spoken_compact = _fold_spoken_tokens(transcript)

    matched_entities: list[str] = []
    normalized_matches: list[str] = []
    missing_entities: list[str] = []

    for ent in expected_entities:
        reason = _check_entity_equivalence(ent, transcript, hyp_compact, hyp_digits_only, hyp_spoken_compact)
        if reason is not None:
            matched_entities.append(ent)
            if reason in {"12h_time", "trailing_zero", "spoken_words"}:
                normalized_matches.append(f"{ent} ({reason})")
        else:
            missing_entities.append(ent)

    entity_survival = (
        round(len(matched_entities) / float(len(expected_entities)), 4)
        if expected_entities
        else 1.0
    )

    ref_script = detect_script_profile(strip_tts_control_tags(reference_text))
    hyp_script = detect_script_profile(transcript)
    script_mismatch = (
        (ref_script["has_devanagari"] and not hyp_script["has_devanagari"] and hyp_script["has_latin"])
        or (ref_script["has_other_indic"] and not hyp_script["has_other_indic"] and hyp_script["has_latin"])
    )

    leaked_tags = detect_leaked_tags(reference_text, transcript)
    flags: list[str] = []
    if expected_entities and missing_entities:
        flags.append("P1_ENTITY_DROP")
    if leaked_tags:
        flags.append("P1_TAG_LEAKED_ALOUD")
    if script_mismatch:
        flags.append("WARN_SCRIPT_MISMATCH")
    if wer >= 0.4:
        flags.append("WARN_HIGH_WER")

    return {
        "reference_normalized": ref_norm,
        "transcript_raw": transcript,
        "transcript_normalized": hyp_norm,
        "wer": min(wer, 3.0),
        "cer": min(cer, 3.0),
        "expected_entities": expected_entities,
        "matched_entities": matched_entities,
        "normalized_matches": normalized_matches,
        "missing_entities": missing_entities,
        "entity_survival_rate": entity_survival,
        "script_mismatch": script_mismatch,
        "leaked_tags": leaked_tags,
        "word_diff": compute_word_diff(ref_words, hyp_words),
        "flags": flags,
    }
