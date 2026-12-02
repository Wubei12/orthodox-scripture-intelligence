"""Regenerate coverage reports offline from the installed database."""

import json
from pathlib import Path
from osi.db import connect
from osi.search import coverage

root = Path(__file__).resolve().parents[1]
db = connect(root / "data/osi.sqlite")
reports = {}
lines = [
    "# Canonical coverage report",
    "",
    "Inventory membership and ordering are provisional, not a verified 81-book enumeration. Presence does not establish completeness.",
    "",
]
for edition in db.execute("SELECT * FROM translations ORDER BY is_fixture,id"):
    report = coverage(db, edition["id"])
    reports[edition["id"]] = report
    lines += [
        f"## {edition['name']}",
        "",
        f"Edition: `{edition['id']}`; language `{edition['language']}`; versification `{edition['versification_id']}`.",
        "",
    ]
    if edition["is_fixture"]:
        lines += ["**Synthetic test fixture, NOT Scripture. Exclude these rows from biblical coverage.**", ""]
    coords = db.execute("SELECT count(*) FROM verses WHERE translation_id=?", (edition["id"],)).fetchone()[0]
    present = sum(row["verses"] > 0 for row in report)
    lines += [
        f"{present} inventory books have rows; {coords:,} verse rows; {sum(row['blank_verses'] for row in report)} blank verse texts.",
        "",
        "| Book | Rows | Blank | Status |",
        "|---|---:|---:|---|",
    ]
    for row in report:
        lines.append(f"| {row['name']} | {row['verses']} | {row['blank_verses']} | {row['coverage']} |")
    lines += [""]
lines += [
    "## Outstanding issues",
    "",
    "- No verified 81-book support. Enoch, Jubilees and Ethiopian 1–3 Meqabyan have no real Scripture text.",
    "- No rights-cleared Amharic Scripture is bundled. Nine Amharic rows only test the software.",
    "- Five English source coordinates are whitespace only: Luke 17:36; Acts 8:37; Acts 15:34; Acts 24:7; Romans 16:25. They are retained and flagged.",
    "- Mirror commit and artifact hashes are pinned; independent collation and chapter/verse completeness checks remain outstanding.",
    "- No production mappings or validated cross-references are bundled; equal verse numbers never create automatic alignment.",
    "",
]
(root / "docs/COVERAGE.md").write_text("\n".join(lines))
(root / "docs/coverage.json").write_text(json.dumps(reports, ensure_ascii=False, indent=2) + "\n")
db.close()
