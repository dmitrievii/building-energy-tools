# R2.24 A — Geographic gazetteer core
Base: R2.23 FINAL HF2 (dc81c6cbd32c5ea6187508d8ae2fcf2456ec0a8a).

GeoNames (https://www.geonames.org/), CC BY 4.0, is the geographic-name source. Data are modified by selecting settlement records and generating normalized lookup keys. The original names and geographic identifiers remain unchanged. Data are provided as-is. The database is a separately built candidate, not an EPW station catalog or an authoritative weather location.

Build from a downloaded snapshot (offline) or use --download in a maintenance environment:
```sh
cd tools/climate_analyzer
python scripts/build_geographic_index.py --download --source-dir /tmp/geonames --output /tmp/geographic_index.sqlite3
python -m unittest discover -s tests -p test_geographic_search_r224.py -v
```
Default coverage is cities500 (not every village). Optional allCountries input selects feature class P only. V2 aliases are joined by geonameid; language codes are not restricted to the UI locales. Non-name codes are excluded, historical and colloquial aliases ranked lower. Unicode NFKC/casefold preserves non-Latin scripts; a separate Latin accent fold supports Munchen. No transliteration or fuzzy matching is inferred when absent in source. Country/region labels currently use source names, not localized display names. Exact and indexed prefix searches return distinct IDs, with optional country filtering. One-character queries are exact only. Query result limit is 100; broad prefixes may still scan many indexed aliases, so latency qualification is pending.

SQLite is opened read-only, with a bounded page cache and no network calls. The builder writes a temporary database and replaces the target after checks; metadata stores SHA-256 for each input, counts, coverage, license and Unicode version. Keep source snapshot files for repeatable builds; download mode fetches changing upstream snapshots, not pinned releases. The workflow records database digest, size and real-data lookup timings and publishes a candidate artifact for review.

No application UI, provider routes, scientific algorithms, station catalog, release version, or production deployment is changed in A. Stage B will consume a qualified snapshot and add display localization and autocomplete. Stage C will wire geographic targets to provider-specific station/point selection. Missing index is explicit; future UI must preserve legacy station search. Do not equate settlement coordinates with weather station coordinates.
