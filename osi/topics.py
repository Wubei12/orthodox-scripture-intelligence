import sqlite3
from .normalize import normalize
from .references import parse

SEEDS = [
    ("Love", "ፍቅር", "John 3:16;1 Corinthians 13:1-13;1 John 4:7-21;Matthew 22:37-40"),
    ("Death", "ሞት", "Genesis 3:19;Romans 5:12;Hebrews 9:27;1 Corinthians 15:54-57"),
    ("Suffering", "መከራ", "Job 1-2;Romans 5:3-5;1 Peter 4:12-16"),
    ("Doubt", "ጥርጣሬ", "Mark 9:24;John 20:24-29;James 1:5-8;Matthew 14:28-31"),
    ("Incarnation", "ምሥጢረ ሥጋዌ", "John 1:1-14;Philippians 2:5-11;Hebrews 2:14-18;Isaiah 7:14"),
    ("Holy Trinity", "ምሥጢረ ሥላሴ", "Matthew 3:16-17;Matthew 28:19;2 Corinthians 13:14"),
    ("Baptism", "ምሥጢረ ጥምቀት", "John 3:5;Romans 6:3-5;Acts 2:38;Titus 3:5;1 Peter 3:20-21"),
    ("Eucharist", "ምሥጢረ ቁርባን", "Matthew 26:26-28;John 6:48-58;1 Corinthians 10:16-17;1 Corinthians 11:23-29"),
    ("Resurrection", "ምሥጢረ ትንሣኤ", "John 11:25-26;Matthew 28:1-10;1 Corinthians 15"),
]


def seed(db: sqlite3.Connection) -> None:
    with db:
        for en, am, refs in SEEDS:
            tid = en.lower().replace(" ", "-")
            db.execute("INSERT OR IGNORE INTO topics VALUES(?,?,?)", (tid, en, am))
            for lang, alias in [("en", en), ("am", am)]:
                db.execute("INSERT OR IGNORE INTO topic_aliases VALUES(?,?,?)", (tid, lang, normalize(alias)))
            for (vid,) in db.execute("SELECT id FROM versifications").fetchall():
                for label in refs.split(";"):
                    db.execute(
                        "INSERT OR IGNORE INTO passages(versification_id,label) VALUES(?,?)", (vid, label)
                    )
                    pid = db.execute(
                        "SELECT id FROM passages WHERE versification_id=? AND label=?", (vid, label)
                    ).fetchone()[0]
                    if not db.execute("SELECT 1 FROM passage_ranges WHERE passage_id=?", (pid,)).fetchone():
                        r = parse(label)
                        db.execute(
                            "INSERT INTO passage_ranges(passage_id,book_id,start_chapter,start_verse,end_chapter,end_verse) VALUES(?,?,?,?,?,?)",
                            (pid, r.book, r.start_chapter, r.start_verse, r.end_chapter, r.end_verse),
                        )
                    db.execute(
                        "INSERT OR IGNORE INTO topic_passages VALUES(?,?,'Exploratory',?,'User supplied foundational references','pending human review')",
                        (
                            tid,
                            pid,
                            "Preliminary seed association; numbering and theological classification require review for this edition.",
                        ),
                    )
