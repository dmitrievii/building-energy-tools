# R2.29 — nearest station selection

Production starting point: R2.28 FINAL 120b71f; separate from R2.28 HF2.

- Apply a strict geographic search view limit of seven distinct physical station identities within 30 km from the explicitly chosen gazetteer location. Distance is great-circle distance; filter on the unrounded distance before ordering. Preserve provider coordinates, dataset variants and the immutable full catalogue. The low-level ranking helper remains reusable for unrestricted distance diagnostics when no radius is requested.
- A compact station-name button in each row is the direct row-selection action. The selected row is the primary button; map marker styling and file options use the same provider ID. In Find climate and GeoSphere the selected marker has a larger amber symbol with a dark outline; a map click commits the same station ID and redraws the table. A table click invalidates the previous map event and centers on the selected station. Ordinary map pan/zoom do not remount the map.
- On Compare Climates, select a physical station in the same list and then choose among its actual EPW variants. This route has no station map, so no additional map is introduced.
- Remove redundant manual selector only when a geographic target is active. Clear the location to restore the unrestricted filtered catalogue and its existing manual selector. No radius expansion or provider download occurs automatically.
- EN/DE/ES/RU short labels. Candidate count and distance/selection behavior are covered by unit tests; real browser workflow checks Find climate on mobile and desktop, locale persistence and Compare selection. Actual two-way Leaflet click behavior and GeoSphere provider availability require additional real-browser evidence before production admission.


## R2.29 FINAL integration

R2.28 HF2 production merge 522f9cc2c17a111c4e0fdf2fa2d484f73056bc08 integrated without changing the prior legend/runtime changes. The user confirmed the live heatmaps work. Original R2.29 evidence: 16/16 workflows, 1711 regression tests, 982 subtests, 31 station tests and 23 subtests passed.

The local (maximum seven) map marker layer now uses individually clickable SVG targets at every zoom; the unrestricted world map retains its existing clustered canvas path. A real-app browser test requires both directions of selection in Find climate and provider-backed GeoSphere, and rejects stale map events after a new table selection. Existing mobile/desktop locale and comparison checks remain mandatory.

Inherited baseline evidence: main post-merge runs 9/11 passed including Live Browser Audit. MEM-PERF R11 (46872082509) reports historical R10-vs-current exact JSON differences on line/3D fixtures, repeatable within both variants; psychrometric parity passed. Endurance did not complete its first cycle due to a React Aria checkbox label interception. GeoSphere precipitation/snow live smoke (46872082333) timed out selecting the source mode; it did not establish a provider-data failure. Neither failure is waived, and neither is evidence of a memory leak. The new station browser route does not substitute for the old end-to-end precipitation/snow or endurance gates. Review and reconcile those separately before unconditional production admission.
