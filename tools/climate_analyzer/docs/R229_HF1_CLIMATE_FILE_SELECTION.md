# R2.29 HF1 — canonical climate-file selection

Base: production R2.30, commit 343836fd23bbe4a8a9e4eed7e0d976088363ad4a.
Scope: Find Climate and Compare Climates, including ordinary manual browsing.
The physical station selection (R2.29) remains separate from the climate file selection.
The immutable catalogue station_id denotes the actual EPW archive, not a row number.

- Store an admitted file ID, not an index or translated label. Preserve the ID across language changes and row reordering. If the file leaves the current filtered candidate set, select the first remaining admitted file; on an empty set clear the selection. No cross-station fallback.
- Show a unique ID in each dataset label. Duplicate IDs with conflicting URLs are refused. An exact duplicate catalogue row is deduplicated.
- Bind the native selector to the locale and option generation. Stale callbacks and IDs outside the generation cannot commit.
- The selected metadata row and the download use exactly the same ID-to-row resolution. Keep original catalogue and final provider URL provenance. Existing HTTPS/host, redirect, payload and ZIP safety rules remain in force.
- Refuse ambiguous archives containing multiple EPWs unless exactly one member matches the archive stem. Refuse mismatched declared climatological periods in the selected URL and extracted filename. A provider alias without a declared period is not proof of period equivalence; no inference is made from the EPW meteorological series alone.
- Real-browser checks now choose a non-default climate file, change language, and check actual provider downloads and activated/basket provenance in both routes. Unit tests cover duplicate labels, stale callbacks, reordered/filtered rows, empty candidates, exact URL dispatch, ambiguous archives and conflicting periods.

No change to R2.28 legend rendering or R2.30 scientific psychrometric geometry. The original reported user interaction was not reproduced in the live app before patching; the source weaknesses are directly established. Full integrated regression, real provider requests and live deployment remain subject to qualification.
