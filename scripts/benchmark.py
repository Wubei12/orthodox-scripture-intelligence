"""Measure indexed query latency on the installed local corpus."""

import json
from pathlib import Path
import statistics
import time
from osi.db import connect
from osi.search import search

db = connect(Path(__file__).resolve().parents[1] / "data/osi.sqlite")
timings = []
for _ in range(100):
    for query in ["love", "death", "ፍቅር", "ስላሴ"]:
        start = time.perf_counter()
        search(db, query)
        timings.append((time.perf_counter() - start) * 1000)
print(
    json.dumps(
        {
            "queries": len(timings),
            "median_ms": statistics.median(timings),
            "p95_ms": sorted(timings)[int(len(timings) * 0.95)],
            "max_ms": max(timings),
        },
        indent=2,
    )
)
db.close()
