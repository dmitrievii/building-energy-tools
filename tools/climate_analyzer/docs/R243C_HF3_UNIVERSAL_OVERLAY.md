# R2.43C HF3 — Universal Time Series & Overlay

The existing canonical Overlay page owns the analysis, display, series, resolution, style and export controls. Native GeoSphere, DWD and MeteoSwiss routes forward to that page; fixed-cadence GeoSphere can use both original measured fields and the prepared physical/derived frame. EPW and generated climates retain their established interval operators.

Native reference fields have stable source IDs, translated quantity/statistic labels, native resolution, original timestamps and units. They do not enter interval resampling or joint physical event/multivariate calculations. Native-only categorical fields use separate meteogram panels. Two-axis overlays require no more than two exact units. The global Data filter is the only time-range selector on reference routes. The display is chronological and trims empty edges across selected series, retaining gaps. Calendar or reference observations do not imply interval starts/ends. Filtered export is tidy and carries time kind, source code, quantity, unit, statistic/aggregation, resolution and reference. Physical series keep the existing overlay engine. EPW's existing viewport controls and interannual overlay remain unchanged; mixed/reference chronology and any coarser native reference aggregation require separate qualification before extending them.

CI: nine jobs from HF2 plus focused HF3 regression contracts and AppTest on both Python interpreters. Live measured provider browser checks inherited from HF2 do not by themselves prove interaction with every HF3 route. Production merge requires evidence review.

## HF3A — canonical cadence label recovery

Native resolution remains the internal `Native` enum. The locked resolution control displays only the source cadence (10 min, Hourly, Daily, Monthly, Annual), localized by the existing calendar presentation authority. AppTest checks the exact monthly label and unchanged enum; the four-language by five-cadence matrix verifies all twenty labels. Browser checks use the actual locked control, including its selected input value and source-code suffix, rather than host innerText. All original graph and CSV gates are retained.

## HF3B — canonical figure identity and numerical reconciliation

The overlay identifies itself with independent Plotly layout and trace metadata. Browser qualification requires the exact canonical title after removal of bold styling, a unique visible scatter chart, date axis, correct unit, source identity, native cadence and gap behavior. The exported filtered CSV is parsed with quoted-cell support and reconciled with rendered coordinates and provider records inside the observed envelope, preserving nulls and enforcing the existing 1e-10 absolute tolerance. A failed render emits the actual graph metadata/axis snapshot. This does not change observation values, aggregation or admissibility.
