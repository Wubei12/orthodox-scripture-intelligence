"""Acquire EOTC-linked Wazéma pages into a private local source trial."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import re
from urllib.request import urlopen
from urllib.parse import urljoin

from osi.catalog import NAMES, book_id
from osi.candidates import import_candidate, import_document, parse_wazema

BASE = "http://www.gzamargna.net/html/"
# Explicit mapping checked against the source index's Amharic book labels.
ORDER = (
    NAMES[:18]
    + ["Psalms"]
    + NAMES[19:28]
    + ["Amos", "Micah", "Joel", "Obadiah", "Jonah"]
    + NAMES[33:58]
    + ["1 Peter", "2 Peter", "1 John", "2 John", "3 John", "James", "Jude", "Revelation"]
)


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--db", type=Path, default=Path("data/private-archive/candidates.sqlite"))
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    tasks = []
    # Psalms uses a case-sensitive .HTM URL; remaining numbers skip it.
    for i, name in enumerate(ORDER):
        suffix = ".HTM" if i == 18 else (".html" if i == 0 else str(i if i < 18 else i - 1) + ".html")
        tasks.append((name, "ga_merbebiya_2002_metshafqdus_" + suffix))

    def fetch(task):
        name, filename = task
        try:
            frame_path = args.cache / filename
            if not frame_path.exists():
                with urlopen(BASE + filename, timeout=45) as response:
                    frame_path.write_bytes(response.read())
            raw = frame_path.read_bytes()
            frames = re.findall(rb"<frame\b[^>]*\bsrc=[\"\']([^\"\']+)", raw, re.I)
            body = next(x.decode("ascii") for x in frames if b"body_" in x.lower())
            url = urljoin(BASE + filename, body)
            path = args.cache / url.rsplit("/", 1)[-1]
            if not path.exists():
                with urlopen(url, timeout=45) as response:
                    path.write_bytes(response.read())
            try:
                rows = parse_wazema(path.read_bytes(), book_id(name))
            except ValueError as error:
                return {"book": book_id(name), "path": str(path), "url": url, "error": str(error)}
            return {
                "book": book_id(name),
                "path": str(path),
                "url": url,
                "passages": len(rows),
                "chapters": max(r["chapter"] for r in rows),
                "positions": sum(r["verse_end"] - r["verse"] + 1 for r in rows),
            }
        except Exception as error:
            return {"book": book_id(name), "error": str(error)}

    results = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for result in pool.map(fetch, tasks):
            if "path" in result:
                import_document(
                    args.db,
                    Path(result["path"]),
                    result["url"],
                    result["book"],
                    result.get("error", "Numbered passages parsed; unreviewed"),
                )
            if "error" not in result:
                import_candidate(args.db, Path(result["path"]), result["url"], result["book"])
            results.append(result)
            print(json.dumps(result), flush=True)
    (args.db.parent / "coverage.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
