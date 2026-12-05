# Orthodox Scripture Intelligence (OSI)

A local, open-source Scripture research MVP built with Python 3.12+, uv, SQLite FTS5, Pydantic and Streamlit. Source code is MIT. Biblical data retain separate licenses.

**The target is the Ethiopian Orthodox 81-book canon. Current text imports are incomplete. Actual Amharic editions are available privately for local study; synthetic fixtures remain separately labeled.** See [coverage](docs/COVERAGE.md), [source register](docs/DATA_SOURCES.md) and [review backlog](docs/REVIEW_BACKLOG.md).

## Launch

From this directory, after the initial dependency installation:

```bash
uv sync --locked
uv run streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

In the prepared checkout you can also use `./run.sh` from any working directory. Open http://localhost:8501. A ready local `.venv` is also supplied in the working checkout: `.venv/bin/streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false`. That environment is machine-local and is not part of source control or the portable archive.

The app initializes `data/osi.sqlite` from bundled edition JSON on first start. Set `OSI_DB` to choose a different database. Normal searches and exports never call the network. For command-line use:

```bash
uv run osi --db data/osi.sqlite init
uv run osi --db data/osi.sqlite import data/editions/web.json
uv run osi --db data/osi.sqlite search 'John 3:16' --mode Reference
uv run osi --db data/osi.sqlite search 'Holy Trinity' --mode Topic
uv run osi --db data/osi.sqlite coverage EDITION_ID
```

Adding a later edition to an existing database requires the explicit import command; the app does not automatically mutate existing installed editions.

## Features

- English/Amharic Unicode keyword and exact token-phrase search, safely quoted FTS queries, stable BM25 ranking.
- Reference ranges and chapter context scoped to the imported edition; invalid/missing coordinates do not create verses.
- Nine bilingual topics with user-supplied reference seeds and explicit pending theological review status.
- Translation, language, testament and book filters; paginated results.
- Source URL, license, imported artifact hash and provenance on each result.
- Only explicitly verified parallel mappings and cross-reference edges are shown. None are assumed from equal numbering.
- Persistent local research collections, text/Markdown exports, native code-block copy controls.
- Per-edition missing-book reports and preliminary reference-coordinate validation.

## Structure

`app.py` is the UI. `osi/` contains database/schema, ingestion, normalization, references, search, topics, collections and CLI services. `data/editions/` holds validated edition documents; `data/raw/` and the acquisition manifest preserve upstream data evidence. `scripts/` contains explicit acquisition and benchmark tools; `tests/` contains service and Streamlit tests. `docs/` holds architecture, sources, coverage, implementation plan, review backlog, roadmap and validation results.

## Reproducible acquisition and import

The included edition JSON can be imported offline. To reproduce the optional English acquisition, use the full commit recorded in `data/acquisition-manifest.json` URLs:

```bash
uv run python -m scripts.acquire --revision FULL_COMMIT_SHA
```

Downloads are explicit, cached and pinned; original text fields are preserved as segments and raw artifact hashes are recorded. See `osi/ingest.py` for the strict edition schema and `data/editions/am-fixture.json` for an example. Unknown books, duplicate coordinates and changed bytes under an existing edition ID are rejected. To update a translation, create a new edition ID and versification identity, then validate alignment independently. Permission assertions require human source review. Explicitly reviewed cross-references or mappings can be loaded with `uv run osi import-links reviewed-links.json`; `osi/links.py` defines the strict endpoint/reviewer/provenance schema. Each endpoint must identify an existing edition, book, chapter, verse and segment; pending edges remain hidden.

## Development

```bash
uv run pytest --cov=osi --cov-report=term-missing
uv run ruff check .
uv run mypy osi
uv run python -m scripts.benchmark
```

Known MVP limits: Church-published 81-entry target is available, but edition/grouping mappings require scholarly review; actual Amharic editions remain private source trials; no verified cross-edition/cross-reference dataset; phrase matching is by normalized tokens within a verse; no stemming; meaning retrieval is available separately from keyword matching; limited reference aliases;  chapter completeness requires external source manifests. UI targets local research and does not implement multi-user authentication. Keep the server bound to localhost.

Next priorities: permission-cleared Amharic texts, authoritative canon inventory, complete verse manifests and theological review before semantic or patristic expansion.

### Actual Amharic source trial

This local checkout includes a private, unreviewed 66-book source reader and 50-book numbered search trial from the Amharic HTML source linked by the EOTC archive. Open **Amharic source trial** and search `John 3:16`. It is separate from validated translations and is not included in the distributable dataset. See [trial findings](docs/EOTC_ARCHIVE_TRIAL.md) for source provenance, combined verse ranges and remaining review requirements.

The supplied Bible.org archive is now available as **Bible.org / Interlitt — personal study** in the **Amharic source edition** selector. Its 66 books are readable offline; most chapters support reference and keyword search. Source numbering problems are listed in the coverage report.

### Ethiopian Orthodox 81-book scope

Open **81-book canon** to see the Church-published 46 OT + 35 NT enumeration, candidate local sources, and missing texts. Its grouped entries are not equivalent to adding fifteen names to a Protestant 66-book list. The old flat working book inventory remains an internal edition-ID registry; it is not the authoritative canon view.

The Nehemiah Amharic Jubilees source is a candidate for expanding coverage. Its live deployment was paused during inspection, so no original text was acquired or imported.

Imported private Amharic editions are now included in the main **Search** tab. Select an Amharic **Translation**, or set **Display language** to **Amharic**. Reference-shaped queries are detected in Keyword mode; `ዮሐንስ 3፥16` is accepted. Synthetic fixtures are excluded from normal All-edition searches and remain accessible only when their test edition is selected. Private source results retain notices and are not silently promoted to validated catalog editions.

### Meaning search (local semantic retrieval)

**Meaning** is the default search mode. Enter a word or a short description such as `forgiveness`, `feeling afraid and needing courage`, or `ይቅርታ`. It compares multilingual passage embeddings, so a verse can rank without containing the query word. Choose Amharic under Display language for Amharic results, even with an English query. Language and edition quality must be assessed on actual passages; multilingual training does not guarantee equal Amharic performance.

Results are ranked candidates with source text, adjacent imported verses, provenance and an uncalibrated similarity score. They are not theological determinations or a guarantee of all related verses. Only structurally indexed, imported passages participate: reader-only chapters and missing Orthodox books are not semantically searchable yet. Synthetic fixtures are excluded. Search does not generate Bible text, infer translations or cross-edition alignment, or send queries to an online AI service.

One-time setup (requires internet only for installing/downloading):

```bash
python -m pip install '.[semantic]'
python -m scripts.setup_semantic
python -m scripts.build_semantic
```

The model is a pinned, SHA-256-verified `minishlab/potion-multilingual-128M` Model2Vec model. The index and model live under Git-ignored `data/private-semantic/` and `data/models/`. Setup is an explicit command; the app never downloads automatically. The build resumes a matching checkpoint; if imported sources change, move the old checkpoint aside and rebuild. Search refuses stale source snapshots. Meaning results retain each source's rights and review notices; model licensing does not change Scripture licensing.

## Streamlit Community Cloud deployment

Use Repository `Wubei12/orthodox-scripture-intelligence`, Branch `main`,
Main file path `streamlit_app.py`, and Python **3.12** in Advanced settings.
The root entry point executes `app.py` on every Streamlit rerun.
Community Cloud installs the dependencies from the committed `uv.lock` and
`pyproject.toml`; no additional requirements file or system packages are needed.
The server address is supplied by the hosting environment.

A fresh deployment initializes its database from the bundled editions. The
public-domain English WEB and labeled synthetic Amharic fixtures are included.
Private Amharic archives, semantic models and semantic indexes are excluded
from Git and must be provisioned separately with appropriate source permissions.
Meaning search is unavailable until its optional dependencies, model and index
are installed; the bundled editions support Keyword, Phrase and Reference search.
The 81-book canon remains a coverage target, not a claim of complete text coverage.
Cloud-local database changes are ephemeral across rebuilds.
