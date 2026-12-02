# R2.29 — nearest station selection

Production starting point: R2.28 FINAL 120b71f; separate from R2.28 HF2.

- Apply a strict geographic search view limit of seven distinct physical station identities within 30 km from the explicitly chosen gazetteer location. Distance is great-circle distance; filter on the unrounded distance before ordering. Preserve provider coordinates, dataset variants and the immutable full catalogue. The low-level ranking helper remains reusable for unrestricted distance diagnostics when no radius is requested.
- A compact station-name button in each row is the direct row-selection action. The selected row is the primary button; map marker styling and file options use the same provider ID. In Find climate and GeoSphere the selected marker has a larger amber symbol with a dark outline; a map click commits the same station ID and redraws the table. A table click invalidates the previous map event and centers on the selected station. Ordinary map pan/zoom do not remount the map.
- On Compare Climates, select a physical station in the same list and then choose among its actual EPW variants. This route has no station map, so no additional map is introduced.
- Remove redundant manual selector only when a geographic target is active. Clear the location to restore the unrestricted filtered catalogue and its existing manual selector. No radius expansion or provider download occurs automatically.
- EN/DE/ES/RU short labels. Candidate count and distance/selection behavior are covered by unit tests; real browser workflow checks Find climate on mobile and desktop, locale persistence and Compare selection. Actual two-way Leaflet click behavior and GeoSphere provider availability require additional real-browser evidence before production admission.
