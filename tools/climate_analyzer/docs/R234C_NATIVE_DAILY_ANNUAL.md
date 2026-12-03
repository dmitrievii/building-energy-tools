# R2.34C — Native daily and annual GeoSphere candidate

## Source authority

Daily: https://data.hub.geosphere.at/en/dataset/klima-v2-1d
DOI: https://doi.org/10.60669/gs6w-jd70; documented earliest record 1775.

Annual: https://data.hub.geosphere.at/en/dataset/klima-v2-1y
DOI: https://doi.org/10.60669/6yna-mw14; documented earliest record 1768.

Daily fields include both scheduled observations and statistics with different
physical measurement windows. Annual fields are provider-derived climatological
statistics. Dataset-level UTC labels do not establish parameter-specific
measurement boundaries or equal statistical weighting. Native variable
descriptions and units are therefore retained without assigning speculative
canonical aliases. No claim is made that every variable is available from the
earliest dataset date, or that historical records are homogeneous.

## Implementation and use

R2.34C is stacked on the frozen R2.34B-Q candidate commit 53d435b.
The branch is not merged and changes no R2.33 or R2.34B-Q branches.
GeoSphereCalendarAdapter registers five native collections; daily and annual
share calendar transport, native variable definitions, explicit flag requests,
strict response identity and versioned metadata. The other three collections
delegate to the B-Q adapter. Existing hourly and monthly calculation algorithms
are unchanged.

Set IGE_R234C_NATIVE_CALENDAR=1 for candidate UI only. Daily and Annual are
additional resource choices in the same GeoSphere selector, followed by the
existing shared Measured Climate browser, station selection and map. The
request form supports inclusive daily dates or whole annual years. It is
localized in EN/DE/ES/RU; provider descriptions remain in their original
language. Native data activation uses the existing active canonical climate
owner. The new native analysis route admits Overview, Time Series and Overlay
(currently native time-series scatter only), Data Quality and Climate File
Source. Raw data and flags can be exported as CSV. There is no hourly upsampling,
or cross-resolution aggregation, shading, ventilation, hourly heatmap,
psychrometrics, comparison or report capability admission for daily/annual.

The adapter retains original reference-label strings, timestamps, variable
metadata, quality flags, available codebooks and source URLs. Batches are
bounded and use true UTC calendar-label counts, including leap days. Request
ranges are half-open in the universal contract and inclusive to minute
resolution in the legacy HTTP query. Returned labels must lie within the
requested range and contain at most one label per day/year. Actual observation
windows remain unknown. Calendar coverage counts finite numeric records
against the requested number of periods; it is not a quality-controlled
completeness claim about underlying hourly measurements.

The legacy integer nominal native_interval_minutes is retained for compatibility
(1440 or 525600). It is not used for native calendar counts or energy integration.
Provider metadata and native values are not reinterpreted as canonical hourly
variables. Original nonnumeric codes not representable by the legacy numeric
parser are not qualified; the numeric adapter must be checked against live
metadata and payloads.

## Qualification

Run from tools/climate_analyzer:
    python -m pytest -v tests/test_r234c_native_calendar.py -k 'not test_live_native_archive'

Live opt-in:
    IGE_R234C_LIVE=1 python -m pytest -v -s tests/test_r234c_native_calendar.py -k test_live_native_archive

Synthetic test cases cover all five registrations, leap days, 257-year request
counts, non-overlapping batches, original label and numeric value retention,
flags, missing periods, rejection of wrong station/period, selector routing and
native-only analysis dispatch. No executed result is claimed by this document.

Live qualification must verify the official station 105 and tl_mittel field in
both resources, the actual reference-label convention, quality flags and
additional parameter families. Full existing numerical and browser regression,
candidate locale/session/export checks and scientific mapping of daily/annual
statistics remain admission gates. The old runtime overlays are not removed.
The new selector and analysis surfaces are not yet production qualified.
