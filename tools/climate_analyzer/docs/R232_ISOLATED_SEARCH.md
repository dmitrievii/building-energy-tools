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

## R2.32B — shared comparison catalogue browser
Find Climate and Compare Climates now call the same catalogue/map/file rendering function in app.py, with explicit destination callbacks. Independent namespaces own query, committed choice, filters, map epoch, zoom settings, selected physical station and exact file. Both use the same Climate.OneBuilding catalogue identity and index cache; comparison keeps its own basket and download action. The duplicate geographic input, nearest table and legacy 10,000-file dropdown cap are removed from comparison. Its catalogue remains opt-in; uploads, renaming, removal and calculation paths are unchanged. Real-browser qualification adds comparison draft isolation, complete marker admission, global map selection/reset, exact multi-variant file selection, locale persistence, actual EPW provenance and preservation of the active climate and Find Climate selection. The historical nearest-table helper tests remain valid for their isolated legacy APIs; live comparison browser assertions now target the shared map. CI pending.

## HF1 — shared browser regression reconciliation and final performance admission
On R2.32B the Actual App qualification passed all three draft-isolation routes, including Compare. Production/Cloud failed two obsolete static assertions which assumed helpers lived separately in each page. HF1 checks the actual shared lazy dependency boundary, direct comparison access, upload early return and opt-in catalogue gate. Six sequential scientific-parity lifecycle cycles completed with the warm memory gate passing; the additional concurrent upload phase timed out. HF1 keeps both parallel uploads and all memory, reset, ownership and scientific comparisons, synchronizes on a unique settled uploader and requested filename plus server-rendered Analyze control, performs a single explicit submit, and logs upload network statuses and failure context. The precise prior upload failure remains unproven. Search evidence now appears in CI stdout, records cold/uncached and cached backend timings, input handler and round trip times, rejects missing timing attributes, and gates cached lookup <=50 ms, input handler <=16 ms and exactly one map reconstruction per committed city choice. No production calculation changes. Full integrated CI required.

## HF2 — selected-station highlight recovery
R2.31 stopped sending the legacy five-field local-station selection bits, leaving all global markers purple. HF2 keeps the unmodified four-field base cluster in the base Folium map and adds exactly one yellow (original #f59e0b, radius 10, dark stroke) non-interactive circle in a dedicated pane above marker clusters. It is the only changing feature group. The pinned streamlit-folium 0.27.4 replaces all dynamic groups together, so the global catalogue must be static. Its public on_change callback publishes the current widget event under the supplied key before rerun; HF2 validates epoch and admitted positional identity and updates canonical selection before constructing the overlay. No extra selection rerun; draft autocomplete remains isolated. The legacy limited five-field renderer remains available to its original tests. No map reset on ordinary station clicks. Comparison and Find state stay separate. Browser qualification verifies one yellow overlay, exact coordinates and provider identity, all purple base markers, overlay pointer transparency, unchanged base cluster and marker object identities, previous selection removal, reset, exact EPW and locale persistence. Log actual dynamic update bytes (<4 KiB) and base-script argument bytes: the upstream API still includes the unchanged base script in render messages, so zero wire retransmission on full committed reruns is not claimed. Draft typing must continue to produce zero map render messages and zero rebuilds. No scientific changes. Qualification pending.

## HF2A — highlight registry lifecycle closure
HF2 qualification reached the real station click: one active yellow marker was present, but the upstream dynamic registry held two group references ([1,1]). The pinned streamlit-folium removes its old groups from Leaflet without clearing the array before appending. HF2A adds a tiny Folium macro in the dynamic overlay to retain only currently attached groups before upstream registration. No active layer or base cluster is removed; empty overlays follow the same cleanup. A real pinned-library serialization test verifies ordering and <4 KiB script size. The obsolete GeoSphere key assertion is reconciled with the actual epoch-owned widget key and callback. Browser tests continue requiring exactly one active group, zero detached references and real user clicks; four additional alternating clicks on each map require unchanged viewport, cluster and marker identity, bounded dynamic script, and independently verified selected station. Retain all original draft isolation, map reset, locale and EPW gates. No scientific changes. Qualification pending.
