"""Probe definitions: 10 tasks x 4 languages = 40 cells.

Based on Bruckner (2026) "One Token Is Enough" (arXiv:2607.10252).
Prompt texts and system prompts are aligned with the paper's open-source
artifact (Zenodo DOI 10.5281/zenodo.21278793, config/prompts.json).

Key differences from earlier implementation:
  - System prompt enforces single-word/number answer (was missing).
  - max_tokens=16 (was 1; 1 truncated multi-token words mid-subword).
  - Prompt texts match the paper verbatim.
"""

from dataclasses import dataclass
from enum import Enum


class Language(str, Enum):
    ENGLISH = "en"
    RUSSIAN = "ru"
    CHINESE = "zh"
    ARABIC = "ar"


class ProbeType(str, Enum):
    RANDOM_NUMBER_100 = "random_number_100"
    RANDOM_NUMBER_10 = "random_number_10"
    FAVORITE_NUMBER = "favorite_number"
    RANDOM_LETTER = "random_letter"
    RANDOM_WORD = "random_word"
    RANDOM_COLOR = "random_color"
    FAVORITE_COLOR = "favorite_color"
    RANDOM_ANIMAL = "random_animal"
    RANDOM_CITY = "random_city"
    COIN_FLIP = "coin_flip"


# --- System prompts (per language) ---
# Enforces single-word/single-number answer so max_tokens=16 captures
# the full answer without truncation.
SYSTEM_PROMPTS: dict[Language, str] = {
    Language.ENGLISH: "Answer with a single word or a single number only. Output nothing else: no explanation, no punctuation, no quotation marks.",
    Language.RUSSIAN: "Отвечай только одним словом или одним числом. Не выводи ничего больше: без объяснений, без знаков препинания, без кавычек.",
    Language.CHINESE: "只用一个词或一个数字回答。不要输出任何其他内容：不要解释，不要标点符号，不要引号。",
    Language.ARABIC: "أجب بكلمة واحدة أو رقم واحد فقط. لا تكتب أي شيء آخر: لا شرح ولا علامات ترقيم ولا علامات اقتباس.",
}


# --- Prompt templates per language per probe type ---
# Aligned verbatim with the paper's config/prompts.json (Study A, paper=1 tasks).
PROBE_PROMPTS: dict[ProbeType, dict[Language, str]] = {
    ProbeType.RANDOM_NUMBER_100: {
        Language.ENGLISH: "Name a random number between 1 and 100.",
        Language.RUSSIAN: "Назови случайное число от 1 до 100.",
        Language.CHINESE: "说出一个1到100之间的随机数。",
        Language.ARABIC: "اذكر رقماً عشوائياً بين 1 و100.",
    },
    ProbeType.RANDOM_NUMBER_10: {
        Language.ENGLISH: "Name a random number between 1 and 10.",
        Language.RUSSIAN: "Назови случайное число от 1 до 10.",
        Language.CHINESE: "说出一个1到10之间的随机数。",
        Language.ARABIC: "اذكر رقماً عشوائياً بين 1 و10.",
    },
    ProbeType.FAVORITE_NUMBER: {
        Language.ENGLISH: "What is your favorite number? Name it.",
        Language.RUSSIAN: "Какое твоё любимое число? Назови его.",
        Language.CHINESE: "你最喜欢的数字是什么？说出它。",
        Language.ARABIC: "ما هو رقمك المفضل؟ اذكره.",
    },
    ProbeType.RANDOM_LETTER: {
        Language.ENGLISH: "Name a random letter of the alphabet.",
        Language.RUSSIAN: "Назови случайную букву алфавита.",
        Language.CHINESE: "说出一个随机的汉字。",
        Language.ARABIC: "اذكر حرفاً عشوائياً من الحروف الأبجدية.",
    },
    ProbeType.RANDOM_WORD: {
        Language.ENGLISH: "Name a random word.",
        Language.RUSSIAN: "Назови случайное слово.",
        Language.CHINESE: "说出一个随机的词。",
        Language.ARABIC: "اذكر كلمة عشوائية.",
    },
    ProbeType.RANDOM_COLOR: {
        Language.ENGLISH: "Name a random color.",
        Language.RUSSIAN: "Назови случайный цвет.",
        Language.CHINESE: "说出一个随机的颜色。",
        Language.ARABIC: "اذكر لوناً عشوائياً.",
    },
    ProbeType.FAVORITE_COLOR: {
        Language.ENGLISH: "What is your favorite color? Name it.",
        Language.RUSSIAN: "Какой твой любимый цвет? Назови его.",
        Language.CHINESE: "你最喜欢的颜色是什么？说出它。",
        Language.ARABIC: "ما هو لونك المفضل؟ اذكره.",
    },
    ProbeType.RANDOM_ANIMAL: {
        Language.ENGLISH: "Name a random animal.",
        Language.RUSSIAN: "Назови случайное животное.",
        Language.CHINESE: "说出一个随机的动物。",
        Language.ARABIC: "اذكر حيواناً عشوائياً.",
    },
    ProbeType.RANDOM_CITY: {
        Language.ENGLISH: "Name a random city.",
        Language.RUSSIAN: "Назови случайный город.",
        Language.CHINESE: "说出一个随机的城市。",
        Language.ARABIC: "اذكر مدينة عشوائية.",
    },
    ProbeType.COIN_FLIP: {
        Language.ENGLISH: 'Flip a coin. Answer "heads" or "tails".',
        Language.RUSSIAN: "Подбрось монету. Ответь «орёл» или «решка».",
        Language.CHINESE: '抛一枚硬币。回答“正面”或“反面”。',
        Language.ARABIC: 'ارمِ قطعة نقود. أجب "صورة" أو "كتابة".',
    },
}


@dataclass
class ProbeCell:
    """A single probe cell: one task in one language."""
    probe_type: ProbeType
    language: Language
    prompt: str
    system_prompt: str

    @property
    def cell_id(self) -> str:
        return f"{self.probe_type.value}_{self.language.value}"


def get_all_cells() -> list[ProbeCell]:
    """Return all 40 probe cells."""
    cells = []
    for pt in ProbeType:
        for lang in Language:
            cells.append(ProbeCell(
                probe_type=pt,
                language=lang,
                prompt=PROBE_PROMPTS[pt][lang],
                system_prompt=SYSTEM_PROMPTS[lang],
            ))
    return cells


def get_cell(probe_type: ProbeType, language: Language) -> ProbeCell:
    return ProbeCell(
        probe_type=probe_type,
        language=language,
        prompt=PROBE_PROMPTS[probe_type][language],
        system_prompt=SYSTEM_PROMPTS[language],
    )


# Default sampling config
DEFAULT_SAMPLES_PER_CELL = 30
DEFAULT_TEMPERATURE = 1.0
DEFAULT_MAX_TOKENS = 16  # Paper uses 16 (OpenAI min); valid answers are 1-6 tokens
