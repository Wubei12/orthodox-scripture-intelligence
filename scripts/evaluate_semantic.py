"""Write inspectable retrieval samples, without treating them as theological judgments."""

import json
from pathlib import Path
from osi.semantic import meaning_search

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    report = []
    for query in ["forgiveness", "feeling afraid and needing courage", "care for poor people", "ይቅርታ", "ፍቅር"]:
        for language in ["en", "am"]:
            rows, total = meaning_search(
                root,
                query,
                language=language,
                limit=10,
                edition="private-bibleorg" if language == "am" else None,
            )
            report.append(
                dict(
                    query=query,
                    language=language,
                    searched=total,
                    results=[
                        dict(
                            book=r["book"],
                            chapter=r["chapter"],
                            verse=r["verse"],
                            verse_end=r["verse_end"],
                            similarity=r["similarity"],
                            contains_query=query.casefold() in r["text"].casefold(),
                            text=r["text"],
                        )
                        for r in rows
                    ],
                )
            )
    target = root / "data/private-semantic/evaluation.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    for r in report:
        print(r["query"], r["language"], [(x["book"], x["chapter"], x["verse"]) for x in r["results"][:5]])
