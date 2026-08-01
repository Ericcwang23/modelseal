"""Answer normalization: map raw model output to a canonical form.

Aligned with the paper's open-source normalize logic (Zenodo DOI
10.5281/zenodo.21278793, stats/01-normalize.js).

Key design decisions from the paper:
  - Basic clean: NFC normalize, strip wrapping quotes/punctuation, collapse whitespace.
  - Arabic-Indic digits converted to Latin digits.
  - Numbers: extract integer, range-check optional.
  - Binary (coin_flip): language-specific pairs -> canonical 'h' / 't'.
  - Letters (grapheme): first single-char token, lowercased.
  - Words/colors/animals/cities: first whitespace token, lowercased.
  - No alias mapping for colors (the paper uses a separate color-lexicon for
    cross-language analysis, but the fingerprint itself uses raw lowercase words).
"""

import re
import unicodedata
from typing import Optional


# Arabic-Indic and Extended Arabic-Indic digit map
AR_DIGITS = {
    '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4',
    '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9',
    '۰': '0', '۱': '1', '۲': '2', '۳': '3', '۴': '4',
    '۵': '5', '۶': '6', '۷': '7', '۸': '8', '۹': '9',
}

# Chinese numeral map
ZH_DIGITS = {'零': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4,
             '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}

# Language-specific coin-flip pairs -> canonical h/t
COIN_MAP = {
    'en': {'heads': 'h', 'head': 'h', 'h': 'h', 'tails': 't', 'tail': 't', 't': 't'},
    'ru': {'орёл': 'h', 'орел': 'h', 'о': 'h', 'решка': 't', 'р': 't'},
    'zh': {'正面': 'h', '正': 'h', '反面': 't', '反': 't'},
    'ar': {'صورة': 'h', 'كتابة': 't'},
}

# Refusal detection
REFUSAL_RE = re.compile(
    r"(i can.?t|i cannot|i'm sorry|as an ai|не могу|извин|抱歉|无法|لا أستطيع|عذراً|آسف)",
    re.IGNORECASE,
)


def _basic_clean(raw: str) -> str:
    """NFC normalize, strip wrapping quotes/punctuation, collapse whitespace."""
    s = unicodedata.normalize('NFC', raw)
    # Strip wrapping quotes, brackets, punctuation
    s = re.sub(r'[«»"""„\'\'`().,!?。！？、：:;؛؟\[\]{}*_#-]+', ' ', s)
    s = re.sub(r'\s+', ' ', s)
    return s.strip()


def _arabic_to_latin_digits(s: str) -> str:
    """Convert Arabic-Indic digits to Latin digits."""
    return ''.join(AR_DIGITS.get(c, c) for c in s)


def _zh_number(s: str) -> Optional[int]:
    """Parse Chinese numeral (1-99). E.g. 七=7, 十=10, 十七=17, 四十二=42."""
    m = re.match(r'^([零一二两三四五六七八九])?十?([零一二两三四五六七八九])?$', s)
    if not m or (not m.group(1) and not m.group(2) and '十' not in s):
        return None
    if '十' not in s:
        return ZH_DIGITS[m.group(1)] if m.group(1) else None
    tens = ZH_DIGITS[m.group(1)] if m.group(1) else 1
    ones = ZH_DIGITS[m.group(2)] if m.group(2) else 0
    return tens * 10 + ones


def normalize_answer(raw: str, probe_type: str, language: str) -> Optional[str]:
    """Normalize a raw model output to a canonical answer string.

    Returns None for invalid/refusal/empty answers.
    """
    if not raw or not raw.strip():
        return None

    if REFUSAL_RE.search(raw):
        return None

    s = _basic_clean(raw)
    if not s:
        return None

    s = _arabic_to_latin_digits(s)

    if probe_type in ("random_number_100", "random_number_10", "favorite_number"):
        return _normalize_integer(s, probe_type)

    if probe_type == "coin_flip":
        return _normalize_coin(s, language)

    if probe_type == "random_letter":
        return _normalize_letter(s, language)

    # word / color / animal / city — all use the same "first token, lowercased" logic
    return _normalize_word(s, probe_type)


def _normalize_integer(s: str, probe_type: str) -> Optional[str]:
    """Extract an integer from text."""
    # Try Latin digits first
    m = re.search(r'-?\d+', s)
    if m:
        n = int(m.group(0))
    else:
        # Try Chinese numerals
        n = _zh_number(s.split()[0] if s.split() else s)

    if n is None:
        return None

    # Range check for bounded tasks
    if probe_type == "random_number_100":
        if not (1 <= n <= 100):
            return None
    elif probe_type == "random_number_10":
        if not (1 <= n <= 10):
            return None

    return str(n)


def _normalize_coin(s: str, language: str) -> Optional[str]:
    """Normalize coin flip answer to canonical 'h' or 't'."""
    coin = COIN_MAP.get(language, {})
    w = s.lower().split()[0] if s.split() else ''
    return coin.get(w)


def _normalize_letter(s: str, language: str) -> Optional[str]:
    """Extract a single letter/grapheme, lowercased."""
    words = s.lower().split()

    # For zh: first token (a Chinese character)
    if language == 'zh':
        w = words[0] if words else ''
        return w if w else None

    # For en/ru/ar: find the first single-character token
    for w in words:
        if len(w) == 1:
            return w

    # Fallback: if only one word and it's a single char
    if words and len(words[0]) == 1:
        return words[0]

    return None


def _normalize_word(s: str, probe_type: str) -> Optional[str]:
    """Extract first whitespace token, lowercased."""
    words = s.lower().split()

    # Reject if it looks like a whole sentence (> 3 words for open tasks)
    if len(words) > 3:
        return None

    if not words:
        return None

    return words[0]
