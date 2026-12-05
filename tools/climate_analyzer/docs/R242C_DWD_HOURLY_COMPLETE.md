# R2.42C — Complete DWD Hourly product integration

Independent branch from R2.41 FINAL. Official DWD v24.03 (2024-03-29)
DESCRIPTION_obsgermany_climate_hourly_<product>_en.pdf and historical listings
for all newly integrated products; R2.41 parameter census run 47554050606.
15 products; 57 fields, 42 newly registered (27 numeric incl. one direction,
15 categorical/text). Original station and UTC candidate reference-time
qualification retained. No automatic assumption of exact hourly windows;
legacy WOZ/MOZ/MESZ and unresolved old clocks remain unadmitted.
ST original WOZ timestamp retained as provenance (not physical parameter);
ST SD_LBERG and ZENIT keep approximate nearest-hour labels.
Separate source identities for duplicate TD/TF temperatures, TF pressure,
cloud_type/cloudiness total cover and SYNOP wind. TF P_STD cannot substitute
P0. Cloud oktas converted to tenths; unknown cloud code excluded only from
physical chart projection, raw values preserved. Weather, cloud and
precipitation codes and source descriptions retained as categories.
WRTR=9 and WW=-1 remain reported unknown codes, not confirmed weather.
Category time-series markers, record frequencies, raw export, label-only
comparison. Canonical scalar explorer reused with reference-statistic gates.
Depth 2/5/10/20/50/100 cm sorted numerically. Specialized combined soil
profile expansion awaits consolidation with R2.42A dynamic depth engine.
Old bundled seed remains readable; missing 15-product manifest forces
nonblocking refresh. No refreshed seed binary included.
Historical sample qualification checks all 15 product headers and selected
real archive observations, including 2015 shallow soil. All source field
witnesses must be present for live gate; absent samples remain blockers.
Legacy shared browser/EPW/full regressions retained. New categorical
figure kernels tested directly; dedicated actual-browser interaction for
new fields is still required in consolidation. No merge or deploy.
