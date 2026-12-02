# Working inventory, not an authoritative enumeration of the 81-book canon.
NAMES = "Genesis|Exodus|Leviticus|Numbers|Deuteronomy|Joshua|Judges|Ruth|1 Samuel|2 Samuel|1 Kings|2 Kings|1 Chronicles|2 Chronicles|Ezra|Nehemiah|Esther|Job|Psalms|Proverbs|Ecclesiastes|Song of Songs|Isaiah|Jeremiah|Lamentations|Ezekiel|Daniel|Hosea|Joel|Amos|Obadiah|Jonah|Micah|Nahum|Habakkuk|Zephaniah|Haggai|Zechariah|Malachi|Matthew|Mark|Luke|John|Acts|Romans|1 Corinthians|2 Corinthians|Galatians|Ephesians|Philippians|Colossians|1 Thessalonians|2 Thessalonians|1 Timothy|2 Timothy|Titus|Philemon|Hebrews|James|1 Peter|2 Peter|1 John|2 John|3 John|Jude|Revelation".split(
    "|"
)
EXTRA = "Enoch|Jubilees|1 Meqabyan|2 Meqabyan|3 Meqabyan|Tobit|Judith|Wisdom|Sirach|Baruch|4 Baruch|Sinodos|Book of the Covenant|Ethiopic Clement|Ethiopic Didascalia".split(
    "|"
)


def book_id(name: str) -> str:
    return name.lower().replace(" ", "-")
