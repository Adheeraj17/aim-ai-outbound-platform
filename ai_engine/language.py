"""Automatic language detection for Telugu, English, Telugu-English, and Hindi."""
import re

TELUGU_SCRIPT_RE = re.compile(r"[\u0C00-\u0C7F]")
DEVANAGARI_SCRIPT_RE = re.compile(r"[\u0900-\u097F]")
LATIN_WORD_RE = re.compile(r"[a-zA-Z]+")

ROMANIZED_TELUGU_MARKERS = {
    "namaskaram", "namaste", "cheppandi", "cheppu", "avunu", "kadu", "kaadu", "ledu",
    "vaddu", "voddu", "kavali", "kaavali", "entha", "eppudu", "ekkada", "tarvata",
    "taruvatha", "ippudu", "parledu", "dhanyavadalu", "meeru", "nenu", "maaku",
    "naaku", "undi", "unnaru", "chudali", "nerchukovali", "abbayi", "ammayi",
    "pillalu", "pani", "busy ga unna", "call cheyandi", "malli", "sarle", "bagundi",
    "telugu", "telugulo", "matladandi",
}

ROMANIZED_HINDI_MARKERS = {
    "namaste", "haan", "nahi", "nahin", "kya", "kitna", "kab", "kahan", "baad",
    "abhi", "chahiye", "seekhna", "hindi", "baat", "karna", "dhanyawad", "theek",
    "samay", "vyast", "dobara",
}


def detect_language(text: str, fallback: str = "Telugu") -> str:
    """Detect Telugu, English, Telugu-English, or Hindi from customer utterance."""
    if not text or not text.strip():
        return fallback

    cleaned = text.strip()
    lower = cleaned.lower()

    # Explicit language preference requests
    if any(p in lower for p in ["speak in english", "in english", "english please", "english lo"]):
        return "English"
    if any(p in lower for p in ["telugu lo", "telugulo", "in telugu", "తెలుగులో"]):
        return "Telugu"
    if any(p in lower for p in ["hindi mein", "in hindi", "हिंदी में"]):
        return "Hindi"

    has_telugu_script = bool(TELUGU_SCRIPT_RE.search(cleaned))
    has_devanagari = bool(DEVANAGARI_SCRIPT_RE.search(cleaned))
    latin_words = [w.lower() for w in LATIN_WORD_RE.findall(cleaned)]

    if has_telugu_script and len(latin_words) >= 2:
        return "Telugu-English"
    if has_telugu_script:
        return "Telugu"
    if has_devanagari:
        return "Hindi"

    telugu_hits = sum(1 for w in latin_words if w in ROMANIZED_TELUGU_MARKERS)
    if any(phrase in lower for phrase in ["busy ga", "call cheyandi", "fees entha"]):
        telugu_hits += 2

    hindi_hits = sum(1 for w in latin_words if w in ROMANIZED_HINDI_MARKERS)

    if telugu_hits >= 1 and len(latin_words) > telugu_hits:
        return "Telugu-English"
    if telugu_hits >= 1:
        return "Telugu"
    if hindi_hits >= 2:
        return "Hindi"
    if len(latin_words) >= 1:
        return "English"

    return fallback
