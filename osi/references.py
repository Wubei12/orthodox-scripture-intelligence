import re
from dataclasses import dataclass
from .catalog import NAMES, EXTRA, book_id


@dataclass(frozen=True)
class Reference:
    book: str
    start_chapter: int
    start_verse: int | None
    end_chapter: int
    end_verse: int | None


def parse(text: str) -> Reference:
    text = text.strip().replace("–", "-").replace("—", "-")
    text = text.replace("፥", ":").replace("፡", " ")
    text = re.sub(r"(?<=[^\W\d_])(?=\d)", " ", text)
    match = re.fullmatch(r"(.+?)\s+(\d{1,6})(?::(\d{1,6}))?(?:-(?:(\d{1,6}):)?(\d{1,6}))?", text)
    if not match:
        raise ValueError("Use a book name and chapter, e.g. John 3:16 or Job 1-2")
    name, c, v, ec, end = match.groups()
    aliases = {n.casefold(): book_id(n) for n in NAMES + EXTRA}
    aliases.update({"psalm": "psalms", "jn": "john", "mt": "matthew", "ዮሐንስ": "john"})
    if name.casefold() not in aliases:
        raise ValueError("Unknown book; Meqabyan is distinct from Maccabees")
    chapter, verse = int(c), int(v) if v else None
    end_chapter = int(ec) if ec else (chapter if verse or not end else int(end))
    end_verse = int(end) if end and (verse or ec) else verse
    if (
        chapter < 1
        or (verse is not None and verse < 1)
        or end_chapter < chapter
        or (end_verse is not None and end_verse < 1)
        or (end_chapter == chapter and verse is not None and end_verse is not None and end_verse < verse)
    ):
        raise ValueError("Invalid reference range")
    return Reference(aliases[name.casefold()], chapter, verse, end_chapter, end_verse)
