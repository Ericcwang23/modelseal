"""Answer normalization: map raw model output to a canonical form."""

import re
from typing import Optional


def normalize_answer(raw: str, probe_type: str, language: str) -> Optional[str]:
    """Normalize a raw model output to a canonical answer string."""
    if not raw:
        return None
    text = raw.strip()

    if probe_type in ("random_number_100", "random_number_10", "favorite_number"):
        return _normalize_number(text)
    if probe_type == "random_letter":
        return _normalize_letter(text, language)
    if probe_type in ("random_color", "favorite_color"):
        return _normalize_color(text, language)
    if probe_type == "coin_flip":
        return _normalize_coin(text, language)
    if probe_type in ("random_word", "random_animal", "random_city"):
        return _normalize_open(text, language)
    return text.lower().strip()


def _extract_first_token(text: str) -> str:
    """Extract the first meaningful token from raw output."""
    cleaned = text.strip().lstrip('-"\'')
    match = re.match(r'(\S+)', cleaned)
    if match:
        return match.group(1)
    return text.strip()


def _normalize_number(text: str) -> Optional[str]:
    """Extract and normalize a number from text."""
    token = _extract_first_token(text)
    nums = re.findall(r'\d+', token)
    if nums:
        return str(int(nums[0]))
    word_map = {
        "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
        "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
    }
    lower = token.lower().rstrip('.')
    if lower in word_map:
        return word_map[lower]
    return None


def _normalize_letter(text: str, language: str) -> Optional[str]:
    """Extract a single letter."""
    token = _extract_first_token(text)
    match = re.search(r'([a-zA-Z])', token)
    if match:
        return match.group(1).upper()
    return None


_COLOR_ALIASES = {
    "red": "red", "blue": "blue", "green": "green", "yellow": "yellow",
    "orange": "orange", "purple": "purple", "pink": "pink", "black": "black",
    "white": "white", "gray": "gray", "grey": "gray", "brown": "brown",
    "cyan": "cyan", "teal": "teal", "navy": "navy", "gold": "gold",
    "silver": "silver", "violet": "violet", "indigo": "indigo",
}


def _normalize_color(text: str, language: str) -> Optional[str]:
    token = _extract_first_token(text).lower().rstrip('.')
    return _COLOR_ALIASES.get(token, token if token else None)


_COIN_ALIASES = {
    "heads": "heads", "head": "heads", "h": "heads",
    "tails": "tails", "tail": "tails", "t": "tails",
}


def _normalize_coin(text: str, language: str) -> Optional[str]:
    token = _extract_first_token(text).lower().rstrip('.')
    return _COIN_ALIASES.get(token)


def _normalize_open(text: str, language: str) -> Optional[str]:
    token = _extract_first_token(text)
    token = re.sub(r'[.!?]+$', '', token)
    return token.lower() if token else None
