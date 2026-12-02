"""Build or resume private local meaning-search vectors."""

from pathlib import Path
from osi.semantic import build_index

if __name__ == "__main__":
    print("Indexed", build_index(Path(__file__).resolve().parents[1]), "source passages", flush=True)
