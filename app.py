import os
from pathlib import Path
import sqlite3
from typing import Any
import streamlit as st
from osi.db import connect
from osi.semantic import meaning_search, meaning_context
from osi.references import parse as parse_reference
from osi.canon import canon_coverage
from osi.candidates import query_candidates, documents
from osi.ingest import import_json
from osi.topics import seed, SEEDS
from osi.search import count, search, context, parallel, crossrefs, coverage, reference_status
from osi.collections import save, load, export


def show_table(rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    keys = list(rows[0])

    def cell(value: Any) -> str:
        return str(value).replace("|", "\\|").replace("\n", " ")

    header = "| " + " | ".join(keys) + " |"
    divider = "| " + " | ".join("---" for _ in keys) + " |"
    body = ["| " + " | ".join(cell(row.get(key, "")) for key in keys) + " |" for row in rows]
    st.markdown("\n".join([header, divider, *body]))


st.set_page_config(page_title="Orthodox Scripture Intelligence", page_icon="📖", layout="wide")
st.title("Orthodox Scripture Intelligence")
st.caption("Ethiopian Orthodox 81-book target • Scripture research • የቅዱሳት መጻሕፍት ጥናት • Local and offline")
root = Path(__file__).parent
# Fixture warnings remain visible even when a search returns no hits.
candidate_path = root / "data/private-archive/candidates.sqlite"
if candidate_path.is_file() or (root / "data/private-archive/bibleorg.sqlite").is_file():
    st.info(
        "Meaning search finds related passages beyond exact words. Choose Amharic in Display language for Amharic results, including when your query is in English."
    )
else:
    st.info(
        "Amharic Scripture is not bundled: Amharic results are synthetic test fixtures pending rights-cleared data."
    )
try:
    db = connect(os.environ.get("OSI_DB", str(root / "data/osi.sqlite")))
    if not db.execute("SELECT 1 FROM translations").fetchone():
        for path in sorted((root / "data/editions").glob("*.json")):
            import_json(db, path)
        seed(db)
except (sqlite3.Error, ValueError) as e:
    st.error(f"Database initialization failed: {e}")
    st.stop()
private_editions = {
    "private-bibleorg": (
        "Amharic — Bible.org / Interlitt (personal study)",
        root / "data/private-archive/bibleorg.sqlite",
    ),
    "private-wazema": ("Amharic — Wazéma (source trial)", root / "data/private-archive/candidates.sqlite"),
}
private_editions = {key: value for key, value in private_editions.items() if value[1].is_file()}
translations = {r["id"]: r["name"] for r in db.execute("SELECT * FROM translations")}
search_editions = {**translations, **{key: value[0] for key, value in private_editions.items()}}
with st.sidebar:
    st.header("Research filters")
    edition = st.selectbox(
        "Translation", ["All"] + list(search_editions), format_func=lambda x: search_editions.get(x, x)
    )
    language = st.selectbox("Display language", ["Bilingual", "English", "Amharic"])
    equivalence = st.checkbox("Match Amharic spelling variants", value=True)
    testament = st.selectbox("Testament", ["All", "OT", "NT"])
    books = {r["id"]: r["name"] for r in db.execute("SELECT * FROM books ORDER BY rowid")}
    book = st.selectbox("Book", ["All"] + list(books), format_func=lambda x: books.get(x, x))
    st.caption("81-book coverage is NOT verified. Meqabyan is distinct from Maccabees.")
    st.caption("All topic classifications await human theological review.")
tab, collections, coverage_tab, source_trial, canon_tab = st.tabs(
    ["Search", "Collections", "Coverage & sources", "Amharic source trial", "81-book canon"]
)
with tab:
    mode = st.radio("Search mode", ["Meaning", "Keyword", "Phrase", "Reference", "Topic"], horizontal=True)
    if mode == "Topic":
        query = st.selectbox(
            "Quick topics",
            [x[0] for x in SEEDS],
            format_func=lambda x: next(en + " — " + am for en, am, _ in SEEDS if en == x),
        )
    else:
        query = st.text_input(
            "Search Scripture", placeholder="forgiveness · feeling afraid · ፍቅር · John 3:16", max_chars=512
        )
    page = st.number_input("Results page", min_value=1, max_value=1000000, value=1, step=1)
    if mode == "Meaning":
        st.caption(
            "Find passages by meaning, even when the query word is absent. English and Amharic queries are supported; language quality varies."
        )
        st.caption(
            "Results are ranked suggestions across imported, indexed passages—not a guarantee of every related verse or a theological classification. The full 81-book text collection is still incomplete."
        )
        if query:
            try:
                with st.spinner("Comparing passage meanings locally…"):
                    semantic_rows, indexed_count = meaning_search(
                        root,
                        query,
                        edition=None if edition == "All" else edition,
                        language={"Bilingual": None, "English": "en", "Amharic": "am"}[language],
                        book=None if book == "All" else book,
                        testament=None if testament == "All" else testament,
                        limit=50,
                        offset=(page - 1) * 50,
                    )
                st.caption(
                    f"{indexed_count:,} indexed source passages considered · {len(semantic_rows)} ranked suggestions on page {page}"
                )
                if not semantic_rows:
                    st.info("No indexed passages match these source filters. Check the 81-book coverage tab.")
                for rank, result in enumerate(semantic_rows, start=(page - 1) * 50 + 1):
                    end = f"–{result['verse_end']}" if result["verse_end"] != result["verse"] else ""
                    st.subheader(
                        f"{rank}. {result['book'].replace('-', ' ').title()} {result['chapter']}:{result['verse']}{end}"
                    )
                    st.caption(
                        result["edition_name"] + " · possible thematic relationship · pending human review"
                    )
                    st.write(result["text"])
                    with st.expander(f"Relevance and source — {result['key']}"):
                        st.write(result["reason"])
                        st.caption(
                            f"Similarity score {result['similarity']:.3f}; a ranking signal, not a probability or proof of relevance. Read the chapter context before drawing conclusions."
                        )
                        st.write("Adjacent imported passages in this edition")
                        for nearby in meaning_context(root, result["key"]):
                            st.write(f"{nearby['chapter']}:{nearby['verse']} {nearby['text']}")
                        st.write(result["notice"])
                        st.write(result["url"])
                        st.code(result["sha256"])
            except (ValueError, OSError, sqlite3.Error) as error:
                st.error(str(error))
    if query and mode != "Meaning":
        if mode == "Keyword":
            try:
                parse_reference(query)
                mode = "Reference"
                st.caption("Detected a Bible reference; searching by chapter and verse.")
            except ValueError:
                pass
        try:
            filters = dict(
                equivalence=equivalence,
                include_fixtures=edition in translations and "fixture" in edition,
                translation=None if edition == "All" else edition,
                book=None if book == "All" else book,
                testament=None if testament == "All" else testament,
                language={"Bilingual": None, "English": "en", "Amharic": "am"}[language],
            )
            private_hits = []
            if language != "English" and mode != "Topic":
                for private_id, (title, path) in private_editions.items():
                    if edition not in ("All", private_id):
                        continue
                    hits = query_candidates(
                        path,
                        query,
                        mode,
                        limit=51,
                        offset=(page - 1) * 50,
                        book=None if book == "All" else book,
                        testament=None if testament == "All" else testament,
                        equivalence=equivalence,
                    )
                    private_hits.extend(hits)
                    st.caption(
                        f"{title} · {len(hits[:50])} results on page {page}"
                        + (" · more available" if len(hits) > 50 else "")
                    )
                    for hit in hits[:50]:
                        end = f"–{hit['verse_end']}" if hit["verse_end"] != hit["verse"] else ""
                        st.subheader(
                            f"{hit['book'].replace('-', ' ').title()} {hit['chapter']}:{hit['verse']}{end}"
                        )
                        st.caption(title + " · unreviewed source transcription")
                        st.write(hit["text"])
                        with st.expander(f"Amharic source details — {private_id}-{hit['id']}"):
                            st.write(hit["notice"])
                            st.write(hit["url"])
                            st.code(hit["sha256"])
            elif mode == "Topic" and edition in private_editions:
                st.info(
                    "Topic classifications are not available for this Amharic source. Use Keyword, Phrase or Reference."
                )
            rows = search(db, query, mode, **filters, limit=51, offset=(page - 1) * 50)
            st.caption(
                f"{count(db, query, mode, **filters)} catalog results · {len(rows[:50])} results on page {page}"
                + (" · more results available" if len(rows) > 50 else " · end of results")
            )
            if not rows and not private_hits:
                st.info("No imported text matches. Check coverage and edition numbering.")
            if mode == "Reference" and edition in translations:
                st.caption(reference_status(db, query, edition))
            collection_name = st.text_input("Save results to collection", value="Research")
            for index, r in enumerate(rows[:50]):
                st.subheader(f"{r['book_name']} {r['chapter']}:{r['verse']}")
                st.caption(
                    r["translation"]
                    + " | "
                    + r["versification_id"]
                    + (" | segment " + r["segment"] if r["segment"] else "")
                )
                if r["is_fixture"]:
                    st.warning("TEST FIXTURE — synthetic search text, NOT Scripture")
                if not r["text"].strip():
                    st.warning(
                        "Source has a blank verse at this coordinate. No text has been supplied or reconstructed."
                    )
                st.write(r["text"])
                if "relationship" in r:
                    st.caption(r["relationship"] + " · " + r["review_status"] + " · " + r["explanation"])
                with st.expander("Context, verified parallels, cross-references & source"):
                    st.write("Chapter context (imported verses only)")
                    st.write("\n\n".join(f"{c['verse']} {c['text']}" for c in context(db, r["id"])))
                    st.write("Verified parallel translations")
                    aligned = parallel(db, r["id"])
                    if not aligned:
                        st.caption("No verified alignment available.")
                    for c in aligned:
                        if c["is_fixture"]:
                            st.warning("TEST FIXTURE — NOT Scripture")
                        st.write(c["translation"] + ": " + c["text"])
                        st.caption(c["link_provenance"] + " · " + c["link_source_url"])
                    st.write("Validated cross-references")
                    linked = crossrefs(db, r["id"])
                    if not linked:
                        st.caption("No validated cross-reference data available.")
                    for c in linked:
                        if c["is_fixture"]:
                            st.warning("TEST FIXTURE — NOT Scripture")
                        st.write(f"{c['book_name']} {c['chapter']}:{c['verse']} {c['text']}")
                        st.caption(c["link_provenance"] + " · " + c["link_source_url"])
                    st.write(r["source_url"])
                    st.caption(r["license"] + " · " + r["provenance"])
                    st.code(r["sha256"])
                    st.code(export([r]), language=None)
                if st.button("Save to collection", key=f"save-{index}-{r['id']}"):
                    save(db, collection_name, r["id"])
                    st.success("Saved locally")
            st.download_button("Export page as text", export(rows[:50]), file_name="osi-research.txt")
            st.download_button(
                "Export page as Markdown", export(rows[:50], True), file_name="osi-research.md"
            )
        except (ValueError, sqlite3.Error) as e:
            st.error(str(e))
with collections:
    names = [r[0] for r in db.execute("SELECT name FROM collections ORDER BY name")]
    if names:
        selected = st.selectbox("Saved collection", names)
        saved = load(db, selected)
        st.text(export(saved))
        st.download_button("Download collection (text)", export(saved), file_name="collection.txt")
        st.download_button("Download collection (Markdown)", export(saved, True), file_name="collection.md")
    else:
        st.info("Save a search result to start a research collection.")
with coverage_tab:
    st.warning(
        "Working book inventory only. Canon grouping, order and completeness require EOTC scholarly review. Presence of verses does not establish completeness."
    )
    for tid, title in translations.items():
        with st.expander(title):
            show_table(coverage(db, tid))
    for source in db.execute("SELECT * FROM sources"):
        st.subheader(source["id"])
        st.write(source["url"])
        st.caption(source["license"])
        st.write(source["provenance"])
        st.code(source["sha256"])
    st.write("Seed reference validation")
    if translations:
        tid = st.selectbox("Validate against edition", list(translations))
        show_table(
            [
                {"topic": en, "reference": ref, "status": reference_status(db, ref, tid)}
                for en, _, refs in SEEDS
                for ref in refs.split(";")
            ]
        )
with source_trial:
    st.subheader("Amharic source trial — የአማርኛ ምንጭ ሙከራ")
    st.warning(
        "Unreviewed source transcription. Translation provenance, text accuracy and redistribution rights require review. This is a private trial, not verified 81-book coverage. No English alignment is assumed."
    )
    trial_sources = {
        "Bible.org / Interlitt — personal study": root / "data/private-archive/bibleorg.sqlite",
        "EOTC-linked Wazéma — source trial": root / "data/private-archive/candidates.sqlite",
    }
    available_sources = {name: path for name, path in trial_sources.items() if path.is_file()}
    if available_sources:
        selected_source = st.selectbox("Amharic source edition", list(available_sources))
        candidate_path = available_sources[selected_source]
    if not available_sources:
        st.info("No private trial has been prepared in this checkout.")
    else:
        docs = documents(candidate_path)
        st.caption(
            f"{len(docs)} source books available for local reading. Numbered search includes structurally parsed chapters. Some chapters may be reader-only. Source numbering issues remain visible in the reader."
        )
        if docs:
            selected_book = st.selectbox("Read Amharic book", [d["book"] for d in docs])
            document = next(d for d in docs if d["book"] == selected_book)
            with st.expander("Read complete source book"):
                st.caption(document["status"])
                st.write(document["url"])
                st.code(document["sha256"])
                st.text(document["text"])
        trial_mode = st.radio("Source trial mode", ["Reference", "Keyword"], horizontal=True)
        trial_query = st.text_input("Search actual Amharic source text", value="John 3:16", max_chars=512)
        try:
            trial_rows = query_candidates(candidate_path.resolve(), trial_query, trial_mode)
            st.caption(f"{len(trial_rows)} trial results shown (maximum 50)")
            for row in trial_rows:
                st.markdown(
                    f"**{row['book'].title()} {row['chapter']}:{str(row['verse']) + ('–' + str(row['verse_end']) if row['verse_end'] != row['verse'] else '')} — Amharic source trial**"
                )
                st.write(row["text"])
                with st.expander(f"Source and review status — {row['id']}"):
                    st.write(row["notice"])
                    st.write(row["url"])
                    st.code(row["sha256"])
        except (ValueError, sqlite3.Error) as error:
            st.error(str(error))
with canon_tab:
    st.subheader("Ethiopian Orthodox canon — 81-book target")
    st.write(
        "The Church-published enumeration has 46 Old Testament and 35 New Testament entries. The 66-book imports are partial source collections within this project's broader scope."
    )
    st.warning(
        "Source book names and groupings differ. Candidate text presence is not verified completeness; unresolved mappings are listed explicitly. Meqabyan is never automatically equated with Western Maccabees."
    )
    manifest, canon_rows = canon_coverage(root)
    st.write(manifest["source_url"])
    st.caption(manifest["status"])
    st.markdown(
        "[Jubilees source candidate](https://nehemiah-osc.org/read-online/jubilees) — indexed Amharic chapters found; live deployment paused at inspection. No text imported."
    )
    show_table(canon_rows)
db.close()
