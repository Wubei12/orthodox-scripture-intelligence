"""Import a local Bible.org Amharic ZIP for offline personal study."""

import argparse
import json
from pathlib import Path

from osi.bibleorg import import_archive


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--db", type=Path, default=Path("data/private-archive/bibleorg.sqlite"))
    args = parser.parse_args()
    report = import_archive(args.archive, args.db)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
