import re
import unicodedata

GROUPS = (
    "ሀሐኀ",
    "ሁሑኁ",
    "ሂሒኂ",
    "ሃሓኃ",
    "ሄሔኄ",
    "ህሕኅ",
    "ሆሖኆ",
    "ሰሠ",
    "ሱሡ",
    "ሲሢ",
    "ሳሣ",
    "ሴሤ",
    "ስሥ",
    "ሶሦ",
    "ጸፀ",
    "ጹፁ",
    "ጺፂ",
    "ጻፃ",
    "ጼፄ",
    "ጽፅ",
    "ጾፆ",
    "አዐ",
    "ኡዑ",
    "ኢዒ",
    "ኣዓ",
    "ኤዔ",
    "እዕ",
    "ኦዖ",
)
TABLE = str.maketrans({c: group[0] for group in GROUPS for c in group})


def normalize(text: str, equivalence: bool = True) -> str:
    text = unicodedata.normalize("NFC", text).casefold()
    if equivalence:
        text = text.translate(TABLE)
    return " ".join(re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE).split())


def fts_query(text: str, phrase: bool = False, equivalence: bool = True) -> str:
    tokens = normalize(text, equivalence).split()
    if not tokens:
        return ""
    return '"' + " ".join(tokens) + '"' if phrase else " AND ".join('"' + t + '"' for t in tokens)
