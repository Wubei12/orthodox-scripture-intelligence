"""Explicit online acquisition of pinned WEB mirror files; never called by app."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import gzip
import hashlib
import json
from pathlib import Path
import urllib.request
from osi.catalog import NAMES, book_id


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", required=True, help="Full TehShrike/world-english-bible commit SHA")
    parser.add_argument("--books", nargs="+", default=NAMES)
    args = parser.parse_args()
    if len(args.revision) != 40 or any(c not in "0123456789abcdef" for c in args.revision):
        parser.error("Pinned lowercase 40-character SHA required")
    if any(n not in NAMES for n in args.books):
        parser.error("Unknown book")
    root = Path(__file__).resolve().parents[1]
    rawdir = root / "data/raw" / args.revision
    rawdir.mkdir(parents=True, exist_ok=True)

    def acquire(name: str) -> tuple[str, str, bytes]:
        filename = ("Song of Solomon" if name == "Song of Songs" else name).replace(" ", "").lower() + ".json"
        url = (
            f"https://raw.githubusercontent.com/TehShrike/world-english-bible/{args.revision}/json/{filename}"
        )
        path = rawdir / filename
        if path.exists():
            data = path.read_bytes()
        else:
            request = urllib.request.Request(url, headers={"Accept-Encoding": "gzip"})
            with urllib.request.urlopen(request, timeout=30) as response:
                data = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
        json.loads(data)
        path.write_bytes(data)
        return name, url, data

    verses = []
    manifest = []
    with ThreadPoolExecutor(max_workers=32) as pool:
        futures = [pool.submit(acquire, name) for name in args.books]
        failures = []
        for future in as_completed(futures):
            try:
                name, url, data = future.result()
            except Exception as error:
                failures.append(str(error))
                print("DOWNLOAD FAILED", error, flush=True)
                continue
            fragments: dict[tuple[int, int], list[str]] = {}
            for record in json.loads(data):
                if record.get("type") not in ("paragraph text", "line text"):
                    continue
                key = (record["chapterNumber"], record["verseNumber"])
                fragments.setdefault(key, []).append(record["value"])
            for key, values in fragments.items():
                verses.append(
                    {
                        "book": book_id(name),
                        "chapter": key[0],
                        "verse": key[1],
                        "text": "".join(values),
                        "fragments": values,
                    }
                )
            manifest.append(
                {
                    "book": name,
                    "url": url,
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "verse_coordinates": len(fragments),
                    "text_segments": sum(len(v) for v in fragments.values()),
                }
            )
            print(name, len(fragments), flush=True)
    if not verses:
        raise RuntimeError("No books downloaded; no edition written")
    verses.sort(
        key=lambda v: (
            NAMES.index(next(n for n in NAMES if book_id(n) == v["book"])),
            v["chapter"],
            v["verse"],
            v.get("segment", ""),
        )
    )
    manifest.sort(key=lambda m: NAMES.index(m["book"]))
    if failures:
        print("Partial acquisition; rerun to retry missing books.", failures, flush=True)
    snapshot = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()[:12]
    edition = {
        "id": "web-mirror-" + args.revision[:12] + "-" + snapshot,
        "name": "World English Bible (JSON mirror; not independently collated)",
        "language": "en",
        "versification": "web-mirror-" + args.revision[:12],
        "source_url": f"https://github.com/TehShrike/world-english-bible/tree/{args.revision}",
        "license": "Public domain Scripture; World English Bible name is a trademark",
        "permission": "public-domain",
        "provenance": "WEB via TehShrike JSON mirror. Original paragraph and poetry fragments retained verbatim; verse text is their ordered concatenation; completeness unverified. License: https://ebible.org/eng-web/copyright.htm",
        "verses": verses,
    }
    target = root / "data/editions/web.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(edition, ensure_ascii=False, indent=2) + "\n")
    (root / "data/acquisition-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{len(verses)} verse records written; original source fragments retained")


if __name__ == "__main__":
    main()
