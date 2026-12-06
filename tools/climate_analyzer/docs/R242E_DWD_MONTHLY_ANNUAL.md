# R2.42E — DWD native monthly and annual products

Candidate based on R2.42D e9410d0 to reuse the daily multi-product design without losing daily integration. A/B/C remain independent and require consolidation. No production merge or deployment.

Each resolution registers 36 published source fields across KL (11), KLINDEX (5), RRINDEX (8), RR (4), weather phenomena (8); 72 resolution-specific fields. Product directories and ZIP prefixes checked against official DWD historical indexes; field semantics corroborated by Wetterdienst monthly/annual registries. Live samples and historical headers remain CI gates.

Sources:
- https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/monthly/
- https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/annual/
- https://wetterdienst.readthedocs.io/en/latest/data/provider/dwd/observation/monthly.html
- https://wetterdienst.readthedocs.io/en/latest/data/provider/dwd/observation/annual.html

Historical archives determine product availability. KLINDEX/RRINDEX lack their own listed station files; KL/RR station metadata supplies coordinates, not observation evidence. Weather station metadata uses the official recent directory, not recent data. Archives without a matching station metadata record are not fabricated. Exact census of such gaps and a regenerated embedded seed are required during qualification/consolidation.

Preserve calendar labels and per-product declared date spans, missingness, source IDs, SHA256 and separately namespaced report QC. Counts are numeric days with integral nonnegative bounds; totals of available published counts are not proof of complete periods. Snow-pack height sums are neither fresh-snow depth nor water equivalent. No hourly reconstruction. Monthly native heatmaps and numeric descriptive charts; annual native time series, histogram and empirical duration curve (not physical hours). Independent source IDs and conservative comparison semantics. Existing KL-only path retained for regression parity.

CI: deterministic source/period/identity/QC/availability/chart tests; live qualification for every registered source field and unknown header detection; existing full regressions and browsers. No local DWD ZIP execution available; CI result required.
