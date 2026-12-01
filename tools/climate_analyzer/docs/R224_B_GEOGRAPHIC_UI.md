# R2.24 B — Shared geographic autocomplete

Schema 2 extends the qualified A snapshot with localized country and administrative names via GeoNames IDs and V2 alternate names. City names use the requested interface language when available; the canonical name is retained for identification. Missing localized names use the original source label, not a fabricated translation. Search and ranking never depend on the interface locale. Population breaks equivalent exact/prefix match ties before alias priority, except historical/colloquial matches rank lower.

The reusable Streamlit component offers a 280 ms debounced Unicode search, a bounded list of 12 results, keyboard navigation and a selected ID that survives language changes. The UI displays signed coordinates, country and region. GeoSphere restricts the search to Austria. The OneBuilding, comparison and point-picker surfaces share the component but keep independent state. Selection is a preview only: C must connect the selected ID to the nearest station candidates or explicitly apply point coordinates. Existing station search and manual coordinates continue unchanged.

The runtime opens a reviewed schema 2 database from IGE_GEOGRAPHIC_INDEX or the default package data path. Missing/incompatible snapshots are reported with localized text and the old controls remain available. No database download or build occurs in an interactive session. CI publishes the candidate SQLite database, provenance, lookup evidence and browser artifacts. Candidate installation, production distribution and resource admission remain pending; do not deploy without a qualified database.

No release version, scientific operators, EPW catalog, or weather-request routes are changed. GeoNames CC BY 4.0 attribution is shown in the widget.
