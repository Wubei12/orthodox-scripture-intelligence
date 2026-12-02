# EOTC-linked Amharic source trial

A local trial is available in the app's **Amharic source trial** tab. Search `John 3:16`, `Ruth 1:1`, or an Amharic keyword. This is actual source text, separate from the synthetic fixtures and validated edition catalog.

The [EOTC archive](https://www.ethiopianorthodox.org/amharic/holybooks/) links from its ecclesiastical books page to the [Wazéma Amharic Bible index](http://www.gzamargna.net/html/amargnametshafqdus.html). Its HTML body pages contain UTF-8 Amharic text, despite legacy metadata encodings. The linked source uses HTTP; HTTPS certificate verification failed and was not bypassed.

Trial extraction: Ruth has 85 source passages in four chapters. John has 864 source passages in 21 chapters, covering 880 numbered verse positions; 16 combined ranges remain intact. The parser preserves decoded text, punctuation and internal spaces, and rejects gaps or duplicate coordinates. It does not invent English alignments or split combined passages.

Sampled archive PDFs for Ruth and Third Meqabyan are image scans without an extractable text layer; their sampled pages appear to be Ge'ez. The directory language does not establish each document's language. These samples were not imported as Amharic.

The HTML index does not establish complete 81-book availability: additional books include preparation notices. Translation identity, transcription accuracy, provenance and redistribution permission still require review. The source credits Welé Negga. The [archive usage notice](https://www.ethiopianorthodox.org/private.html) does not establish permission to distribute a parsed open Bible dataset.

Raw downloads remain in the workspace's private work directory. The local database, `data/private-archive/candidates.sqlite`, is Git-ignored and excluded from the open source dataset. Source URLs and SHA-256 hashes appear with each passage in the trial tab. Do not redistribute the trial database as MIT-licensed Scripture.

Reproduce an import with `python -m scripts.trial_amharic --book ruth --html /absolute/path/to/body-page.html --source-url http://www.gzamargna.net/html/body_ga_merbebiya_2002_metshafqdus_7.html`. Use the John body page ending `_41.html` with `--book john`. Fetching is deliberately separate from parsing.

## Expanded acquisition

All 66 linked core books are now retained in the private reader. Fifty passed numbered parsing; sixteen are readable as source blocks with parsing issues shown. See [book-by-book coverage](AMHARIC_COVERAGE.md). Additional Orthodox books remain missing from this HTML source; this is not complete 81-book support.
