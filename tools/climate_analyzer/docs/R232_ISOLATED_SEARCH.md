# R2.32 — Isolated unified autocomplete

Baseline: R2.31 HF7A FINAL, qualified 30/30 and merged. The input formerly
sent debounced events to the full Streamlit script, rebuilding the Folium
representation and serializing its station payload even when the map viewport
was unchanged.

## Execution contract
- The two unified search controls render in native Streamlit fragments.
  Draft query events, including empty text, update only autocomplete.
- A validated changed selection or explicit clear escalates from the fragment
  to a full app rerun. Selection IDs remain allowlisted by the server.
- Preserve the existing component event acknowledgement, locale generations,
  keyboard navigation, exact IDs, unrestricted global map and committed filters.
- Shared immutable catalogue index: sorted ID ranges, 2/3-gram postings,
  exact full-substring verification, original R2.31 candidate order and limits.
  Registered byte-budgeted resource cache (48 MiB, 3 entries, singleflight).
  A 32-entry result LRU per namespace and catalogue/locale generation is bounded.
- GeoNames remains indexed SQLite; no external geocoding service or bulk browser
  catalogue transfer. Native fragments are isolated, not a separate worker or
  concurrent HTTP service.
- Explicit clear removes navigation/filter; merely deleting draft text does not.
- Qualification-only map-build counter at actual Folium boundary, real browser
  iframe identity, viewport/count stability and map render message witness.
  Record cold/warm backend lookup and user-visible round-trip measurements.
  Target 0 draft map builds/messages and 0 full route executions; target warm
  lookup <=50 ms and input handling <=16 ms are not yet measured production SLAs.
- No scientific changes. No merge/deployment before qualification.

## Integrated qualification additions
The two interpreter station-contract jobs explicitly run R2.32 tests. Visual Walkthrough is triggered by autocomplete/index changes. Real browser evidence includes an empty draft, repeated cached queries, frontend event-handler duration and server lookup duration, no map render message or reconstruction, plus measured post-selection map build count. The one-update and latency targets are reported separately (not fabricated as passing). The clear control stays accessible while a committed choice exists even if the draft field is empty.
