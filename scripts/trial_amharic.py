"""Build a private, unreviewed trial index from locally acquired Wazéma HTML."""

import argparse
import json
from pathlib import Path
from osi.candidates import import_candidate, parse_wazema


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--book", required=True)
    parser.add_argument("--html", type=Path, required=True)
    parser.add_argument("--source-url", required=True)
    parser.add_argument("--db", type=Path, default=Path("data/private-archive/candidates.sqlite"))
    args = parser.parse_args()
    rows = parse_wazema(args.html.read_bytes(), args.book)
    count = import_candidate(args.db, args.html, args.source_url, args.book)
    print(
        json.dumps(
            {
                "book": args.book,
                "imported": count,
                "source_rows": len(rows),
                "chapters": max(r["chapter"] for r in rows),
                "review_status": "unreviewed-local-only",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
