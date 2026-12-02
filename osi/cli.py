import argparse
import json
import logging
from pathlib import Path
from .db import connect
from .ingest import import_json
from .links import import_links
from .search import coverage, search
from .topics import seed


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="data/osi.sqlite")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    imp = sub.add_parser("import")
    imp.add_argument("path", type=Path)
    links = sub.add_parser("import-links")
    links.add_argument("path", type=Path)
    cov = sub.add_parser("coverage")
    cov.add_argument("translation")
    find = sub.add_parser("search")
    find.add_argument("query")
    find.add_argument("--mode", default="Keyword", choices=["Keyword", "Phrase", "Reference", "Topic"])
    args = parser.parse_args()
    with connect(args.db) as db:
        if args.command == "import":
            print(import_json(db, args.path))
            seed(db)
        elif args.command == "import-links":
            print(import_links(db, args.path))
        elif args.command == "init":
            seed(db)
        elif args.command == "coverage":
            print(json.dumps(coverage(db, args.translation), ensure_ascii=False, indent=2))
        else:
            print(json.dumps(search(db, args.query, args.mode), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
