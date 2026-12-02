"""Explicit one-time download of pinned, hash-verified model assets. Never run by UI."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
from urllib.request import urlopen

from osi.semantic import MODEL_NAME, MODEL_REVISION

FILES = {
    "model.safetensors": (
        "model.safetensors",
        "14b5eb39cb4ce5666da8ad1f3dc6be4346e9b2d601c073302fa0a31bf7943397",
    ),
    "tokenizer.json": ("tokenizer.json", "19f1909063da3cfe3bd83a782381f040dccea475f4816de11116444a73e1b6a1"),
    "config.json": ("config.json", "595e4cab2093732efd5dbe084fd5c1826b5eea693b73b4c1fd971672867d2e54"),
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    target = Path(__file__).resolve().parents[1] / "data/models/potion-multilingual"
    target.mkdir(parents=True, exist_ok=True)
    for name, (remote, digest) in FILES.items():
        destination = target / name
        if destination.is_file() and hashlib.sha256(destination.read_bytes()).hexdigest() == digest:
            continue
        temporary = target / (name + ".pending")
        if args.cache:
            shutil.copyfile(args.cache / name, temporary)
        else:
            with (
                urlopen(
                    f"https://huggingface.co/minishlab/potion-multilingual-128M/resolve/{MODEL_REVISION}/{remote}",
                    timeout=60,
                ) as response,
                temporary.open("wb") as output,
            ):
                shutil.copyfileobj(response, output)
        if hashlib.sha256(temporary.read_bytes()).hexdigest() != digest:
            raise ValueError("Downloaded model asset hash mismatch: " + name)
        temporary.replace(destination)
    (target / "manifest.json").write_text(
        json.dumps(
            dict(
                name=MODEL_NAME,
                revision=MODEL_REVISION,
                sha256={n: d for n, (_, d) in FILES.items()},
                license="MIT",
                upstream="https://huggingface.co/minishlab/potion-multilingual-128M",
                conversion="https://github.com/MinishLab/model2vec",
            ),
            indent=2,
        )
    )
    print("Local model assets ready; normal search uses no network.")


if __name__ == "__main__":
    main()
