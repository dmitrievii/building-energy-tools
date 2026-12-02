# R2.31 — unified climate search

Base f1d6df1 (R2.29 HF3 FINAL / R2.28 HF2 / R2.30 FINAL). Find Climate
and GeoSphere each expose one compact autocomplete beside the existing
country/dataset or regional filters. The GeoNames engine and localized
settlement projection are reused; the catalogue contributes station and
exact EPW ID choices. A deliberate Filter catalogue result applies an
explicit catalogue constraint; typing and choosing a locality do not.
Country aliases use the existing GeoNames country-alias table plus the
ISO 3166 alpha-2/alpha-3 mapping generated from pycountry's 249 country
records (no new runtime dependency). Region and dataset text searches
operate on the actual catalogue metadata. No changes to the immutable
weather catalogue or geographic bundle.

A city choice centers the persistent map at the geographic coordinates,
zoom 10, and selects a single nearest initial preview station without any
radius or count restriction. All 26,107 physical stations remain available
in the default OneBuilding snapshot, including beyond 30 km. Clicking
a station or changing an EPW variant does not change the map navigation
generation. Exact file ID search selects the associated physical station
and canonical EPW ID. No weather data is requested until explicit download.
The old configurable global map resource guard remains; its default 50,000
exceeds the full current snapshot. The user can freely pan and zoom.

Removed from map routes: duplicate locality/station field, permanent result
list, separate selected-geographic panel, nearest-station table, seven-station
and 30-km limits, redundant manual station selector. Compact suggestions
collapse on choice or Escape and reopen on focus. GeoNames attribution
remains. Generate Climate's coordinate picker and Compare Climates' nearest
table are intentionally retained (no map-based replacement in those routes).
HF3 climate-file identity, compact labels, archive and download integrity
are preserved.

Qualification covers draft/committed state, exact file IDs, explicit filters,
full marker admission, actual map zoom and marker click, four locales, and
real downloads. Browser tests are updated to require the compact dropdown
rather than the removed nearest table on map routes. CI evidence pending.

## HF1
Exact provider ID matches take priority over prefixes and carry explicit provider identity. The compact dropdown restores an uncommitted query on remount and does not collapse during a pending server receipt. Browser tests reacquire geographic frames after transient detachment and use exact GeoSphere IDs. Reset map changes only the viewport, retaining the selected station/file and explicit catalogue filters; a subsequent committed geographic choice recenters normally. The obsolete manual station list assertion is replaced with the unified search and bounded catalogue cache contract. CI evidence pending; no production admission until all gates pass.

HF1 browser qualification additionally requires Escape/ArrowDown dropdown behavior and real map reset at unchanged provider station count and unchanged selected station/EPW receipt on both map routes.

## HF2
The application exposes the actual localized admitted/total catalogue caption in a stable, visible container. Browser qualification waits for this receipt, not the manifest count or a transient caption snapshot. Map qualification requires the full marker layer, city centering, real zoom/pan, a real distant marker click, exact station/file receipt, persistence and reset. Exact EPW selection reacquires remounted components and retains independent provider URL checks. The hourly browser contract uses the existing resource-extent advisory, station-year UI and canonical station receipt in place of the removed manual selector. Context placement and legacy-control absence remain required. No scientific operators changed. CI evidence pending.

## HF3
Both map routes now seed the viewport on the Folium object when a new map epoch mounts, and omit imperative center/zoom arguments to streamlit-folium. The browser owns pan and zoom between explicit search, filter and reset epochs. Browser tests reacquire the settled Leaflet instance after zoom animation and verify stable viewport through reruns. The hourly dataset context is rendered explicitly before the unified station browser; it no longer depends on the deleted Manual station selection heading. The canonical provider station supplies separate visible ID/name receipts and a scoped station metadata table. Live-provider qualification still requires matching actual table metadata, not merely a receipt. No scientific calculation changes. CI qualification pending.

## HF4
The compact geographic component preserves the existing suggestion DOM and focused result across equivalent Streamlit render messages; changed results restore focus by canonical result ID. ArrowDown opens and focuses the first available suggestion, arrows traverse results and Escape closes the list and restores input focus. The complete checked-in climate/deployment browser MJS inventory was reviewed for retired station-list selectors (46 scripts). Five remaining consumers now use the shared exact-ID browser helper, verifying the actual selected provider receipt (and station name where supplied); the intentional negative assertion and Compare Climates' retained nearest table are unchanged. Dead local-map browser helpers were removed. The global map test writes a separate settled zoom-roundtrip receipt, then still requires real pan, distant station selection, reset, and actual provider EPW provenance. No scientific calculation change. CI qualification pending.

## HF5 FINAL — residual legacy assertion reconciliation
HF4 commit 6a1c34b completed 27/30 GitHub checks. Actual App (including real global map navigation and EPW retrieval), Branch Contract, Visual Walkthrough, provider-backed live smoke and both station-contract matrices passed. The three failed workflows reproduced the same obsolete source assertion in test_geosphere_precip_snow_live_smoke_0_7_1.py. HF5 replaces that assertion with the current exact-provider selection contract: actual unified search input, exact provider-ID result, explicit click, committed station ID and name receipts, preserved selection evidence, and absence of retired manual controls. All other precipitation/snow contracts remain unchanged. No application, browser helper, scientific operator, catalogue or workflow changes. Final CI qualification pending; no merge or deployment admission until completion.

## HF6 FINAL — shared deterministic monthly DataEditor readiness
HF5 final completed 29/30 checks. The sole failed Visual Walkthrough reproduced its missing Glide canvas error on the same commit retry. Existing browser consumers selected the last page-wide dataframe and immediately inspected its canvas after a heading appeared. HF6 scopes the editor to the unique visible monthly request form (measured-variable heading and real Load submit), requires a nonzero rendered canvas, scroll surface, ARIA row count and populated data rows, and observes the same DOM node in two consecutive ready samples before interaction. Five browser consumers share this contract; parameter-set row-count checks use the same scoped editor. A browser fixture exercises delayed mount, replacement, unrelated final table and ambiguous forms. Real provider toggles, keyboard addressing, empty-submit validation, requested dates and loaded-dataset assertions remain unchanged. Production application and scientific code unchanged. Final CI pending.

## HF7 FINAL — monthly transaction and activated provenance
HF6 passed Visual Walkthrough, its delayed/replaced/ambiguous editor fixture, Actual App and both full-regression runtimes (1754 tests plus 1056 subtests); Branch Contract alone timed out after the monthly Load. The fast/load path previously treated Glide accessibility boolean text as authoritative despite the known shadow-state discrepancy. HF7 establishes an empty server-validated baseline for each selection phase, requires a new ready editor generation after parameter-set changes, and physically toggles each requested row exactly once. The shared one-click load qualification verifies active Overview, real source details, exact monthly resource, station ID and parameter set in actual provider query references, then returns to Overview. No automatic retry of a submitted transaction. Failure diagnostics include current body, visible alerts/progress and screenshot. Visual Walkthrough also uses the exact activated-source contract. Added positive/negative provenance regression cases. No production calculation or source UI changes. Final CI pending.

## HF7A FINAL — native monthly route and exact interval
Both HF7 failures logged active Wien Hohe Warte native monthly data and Temperature and extremes (one and sixty valid observations respectively), not provider-load failures. The helper now requires the actual automatic Temperature route, native monthly context and analysis navigation availability before checking the existing active source details and explicitly opening Overview. Branch Contract sets the same 2020-01-01 through 2025-12-31 interval used by the independent provider probe, only in load mode, and verifies exact dates and contiguous provider batch coverage in provenance as well as exact station and parameter IDs. UTC timestamps with and without Z are supported. Synthetic browser checks distinguish native Temperature activation from an Overview-only state; negative provenance cases include mismatched dates and gaps. No production application or scientific operator changes. CI qualification pending.
