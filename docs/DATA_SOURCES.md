# Data-source register — investigated 2026-12-02

## EOTCOpenSource/bible-dataset — blocked for redistribution
https://github.com/EOTCOpenSource/bible-dataset

Inspected recursive GitHub tree, README, translations.json, books.json, apocrypha_books.json and actual data/am1954/John.json. Book JSON has translation/book identifiers and an array of chapter objects, each containing a dictionary from verse number to text. John contains actual Ethiopic verse strings. Metadata reports 66-book am1954 and am2000 sets and 15 additional am2000 books. These counts are publisher/repository assertions, not OSI verification of completeness.

The README attributes much text to Beblia XML and explicitly warns that compilation permission does not establish translation copyright permission. No rights-cleared Amharic translation has been established for bundling. No Amharic Scripture is redistributed here. The application ships a conspicuously labeled synthetic Amharic test fixture instead.

Additional-book catalog uses IDs such as 1_Maccabees, 2_Maccabees and 3_Maccabees. Those labels do not establish correspondence to Ethiopian Meqabyan. No such mapping is imported. Enoch and Jubilees are listed by the repository but their text provenance and completeness have not been verified.

## eBible — public-domain English candidate
https://ebible.org/ and https://ebible.org/eng-web/copyright.htm

Inspected the WEB Classic landing page and translation-specific notice. The WEB text is public domain; its name is a trademark and altered text should not be represented as unchanged WEB. Other eBible translations have their own licenses. The Classic landing page includes ecumenical additions, including Maccabees, which still do not establish Ethiopian Meqabyan coverage. Direct archive requests from this environment returned HTTP 403, so direct upstream bulk ingestion was unavailable.

### WEB JSON mirror fallback
https://github.com/TehShrike/world-english-bible

Inspected actual json/john.json, README and pinned package.json. The mirror package declares `UNLICENSED`; this does not grant permission to redistribute its code or formatting compilation. OSI extracts the underlying public-domain Scripture text and factual verse coordinates only. Raw mirror artifacts are retained locally for audit and excluded from source control and the portable source archive; acquiring them again is an explicit local step. Do not apply MIT or the Scripture public-domain notice to the mirror package as a whole. The JSON is a flat sequence of paragraph markers, text fragments, notes and formatting records. Scripture fragments have chapterNumber, verseNumber, sectionNumber and value. The acquisition adapter retains each prose and poetry fragment exactly in the verse_segments table, with verse text assembled by ordered concatenation; it excludes footnotes/formatting records rather than treating them as Scripture. It does not normalize original strings, concatenate punctuation, or fabricate missing verses. Edition identity is the pinned mirror commit, not an assumed match to the latest eBible release. Upstream fragments, URL hashes and counts are recorded in data/acquisition-manifest.json. The mirror requires independent collation before claims of textual accuracy or completeness. The delivered snapshot has five whitespace-only verse coordinates: Luke 17:36, Acts 8:37, Acts 15:34, Acts 24:7 and Romans 16:25. These source anomalies are retained unchanged and flagged; they must not be treated as complete verse text.

## OpenBible topics — not imported
https://www.openbible.info/topics/

Inspected the topical page and linked download endpoint. Associations reflect crowd behavior and votes and are not EOTC doctrinal review. The metadata license is Creative Commons Attribution, while the ESV quotations have a separate Crossway notice. Do not import ESV quotations under a metadata license. Topic download returned HTTP 403. OSI instead uses the user's nine preliminary seed lists, marked Exploratory and pending review.

## OpenBible cross-references — inspected, quarantined
https://www.openbible.info/labs/cross-references/

Downloaded the actual ZIP and inspected cross_references.txt: tab-separated From Verse, To Verse, Votes and a CC-BY attribution header; abbreviated dot-separated references include destination ranges. The page describes Treasury of Scripture Knowledge and other sources. The archive's labels/votes cannot establish equivalence to an imported edition's versification. No unreviewed edges are exposed as validated cross-references. The schema and query path accept explicitly verified relationships; reviewed conversion tooling is outstanding. Do not copy ESV quotations from the site.

## STEPBible — inspected, not imported
https://github.com/STEPBible/STEPBible-Data

Inspected README and the Versification directory API listing, including TVTMS file name, size and hash. The repository provides Unicode TSV, with some multi-line record formats, under CC BY 4.0, requiring STEP Bible attribution and preservation of change information. TVTMS describes edition-dependent verse mappings and methodology; its existence does not establish mappings for an Amharic edition. Actual full TVTMS download was attempted; consult the investigation manifest for success and hash. No automatic mapping is enabled. Tagged texts, lexicons and AI-authored descriptions need their own appropriate provenance and theological review before expansion beyond Scripture.

## Permissions policy
Application code and original synthetic fixtures: MIT. Imported Scripture: its own license and attribution. JSON imports require an explicit permission assertion; that field is a recorded attestation, not a license detector. The operator must establish rights before importing. Unknown book IDs and Maccabees-to-Meqabyan shortcuts are rejected. Research operations are entirely offline after explicit acquisition.

## Bible.org Amharic collection — candidate, not imported

Inspected 2026-12-02. Directory: https://bible.org/sites/bible.org/resources/foreign/amharic/

The search-indexed introduction at `intro.htm` identifies an Ethiopian Bible Society copyrighted Amharic edition, described as first published in 1962, digitized by Hiruye Stige and Genet, with personal-use downloads permitted. Further permissions are directed to the Ethiopian Bible Society. Treat this as a separate edition candidate; do not merge with Wazéma or assume aligned coordinates.

Search-indexed `gen-01.htm` and `gen-25.htm` expose readable Unicode Amharic with chapter headings and numbered verses, making HTML parsing plausible without OCR. The search representation of Genesis 1 omits some numbers; raw HTML must be checked before concluding the source itself has gaps. Complete book/canon coverage is not established.

Direct HTTP retrieval returned 403; the in-app browser remained on Cloudflare verification. No raw Scripture files were acquired or imported, and no access controls were bypassed. Next acquisition should use an accessible publisher download or user-provided original archive, preserving its notices and source hashes.


### User-supplied Bible.org archive imported

The user supplied `amharicbible.zip`. Its 1,344 entries were read offline without extraction or execution. The exact ZIP is preserved privately with a SHA-256 identity; chapter hashes and original publisher HTML are retained. The archive introduction identifies the edition and digitizers; the personal-use/copyright statement was found on the online introduction, rather than in this older ZIP introduction. The import uses a separate private database and never overwrites the Wazéma source or asserts alignment. See AMHARIC_COVERAGE.md for chapter-level exclusions and totals. Reproduce with `python -m scripts.import_bibleorg /path/to/amharicbible.zip`.


## Nehemiah Jubilees — source candidate, acquisition blocked

https://nehemiah-osc.org/read-online/jubilees

Search-indexed chapter pages expose Amharic Jubilees (መጽሐፈ ኩፋሌ). Direct retrieval returned HTTP 402 and the browser displayed “This deployment is temporarily paused.” Original HTML, edition provenance, text completeness and permissions could not be verified; no Scripture text was imported from search results. Its numbering must be retained as source-specific if acquired later.

## Church-published 81-book enumeration

https://www.ethiopianorthodox.org/english/canonical/books.html

The source lists 46 OT and 35 NT entries, with combined titles in several OT entries and eight NT entries beyond Revelation. A provenance-hashed transcription of the list is stored in data/canon/eotc81.json and shown separately from edition book identifiers. Grouping and textual extent mappings remain candidates. The source English labels “Maccabees” are preserved as source labels, not automatically mapped to Western Maccabees or to Meqabyan texts. The previous flat 81-name working inventory is not used as the canon authority in this view.


## Local meaning-search model

https://huggingface.co/minishlab/potion-multilingual-128M

Revision `73908c3438cf03b6a01bcb9611d62b23d0726f08`, MIT according to model metadata. Model2Vec static multilingual embeddings distilled from BGE-M3, trained on 101 languages according to the model card. Its language coverage does not establish Amharic Bible retrieval accuracy. Setup pins and verifies model, tokenizer and configuration file hashes and uses safe tensor weights rather than executing downloaded model code. Normal queries use only local files. Model evaluation samples are kept private with the dataset because they contain source Scripture text. Initial multilingual E5 benchmarking was too slow for corpus preparation on this CPU; the final retrieval index uses the CPU-oriented Model2Vec model.
