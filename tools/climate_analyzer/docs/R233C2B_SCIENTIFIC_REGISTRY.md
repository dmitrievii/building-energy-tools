# R2.33C2B — Scientific registry candidate

Base is the frozen C2A commit f3f4f7ebb9152458aebb8910089cd52d2c512d3f.
C2B lives in a separate stacked branch; do not merge until C2A evidence and
cross-provider integration have been reconciled.

Sources:
- https://opendatadocs.meteoswiss.ch/general/download
- https://opendatadocs.meteoswiss.ch/a-data-groundbased/a1-automatic-weather-stations
- https://opendatadocs.meteoswiss.ch/general/faq
- https://wetterdienst.readthedocs.io/en/latest/data/provider/meteoswiss/observation/index.html
  and its five parameter tables.

## Registry and admission
107 candidate codes (24/22/23/19/19 for t/h/d/m/y): 102 in five third-party
documentation tables and five additional official main codes (km/h wind/gust,
QNH and geopotential heights). This is NOT a verified complete official CSV list.
Each code has a quantity, source and normalized unit, resolution, source
statistic, timing, physical bounds and height/depth where documented.
Every official dictionary row is retained in audit evidence. Unknown codes,
metadata mismatches and absent inventory windows are never silently admitted.
Aliases remain separate until source equivalence has been verified.
No substitution of QFF/QNH for QFE, total for liquid precipitation, automatic
for official snow, 5 cm air temperature for 2 m, or instantaneous for mean.
New quantity names are candidate scientific keys, not production canonical
schema additions. Source values remain available alongside normalized values.

## Physical time and quality
UTC interval boundaries for t/h/d/m/y; pre-2018 hourly SYNOP end offset +40 min.
Historical hourly snapshots require separate timing evidence and are refused.
Daily precipitation physical interval starts at 06 UTC; automatic snow is a
snapshot at 06 UTC, not an interval statistic. Monthly and annual precipitation
boundary conventions remain unqualified for reaggregation. No synthetic finer
records. Before 1981 the ten-minute file may contain sparse manual observations.
Quality provenance separates raw flag, documented meaning, source lifecycle,
review status, validation status, observation status, revision and retrieval.
MeteoSwiss quality remains unknown per value absent authoritative evidence.
The DWD and GeoSphere quality dictionaries are not replaced by this candidate.

## Calendar operators
Duration-weighted means, interval sums, absolute extrema; UTC calendar days,
Monday weeks, calendar months, DJF/MAM/JJA/SON and years. DJF labels December.
Leap years use actual bounds. Reject overlapping intervals, crossing target
boundaries and upsampling. No apportionment of source extrema or totals.
Default complete source-interval coverage; optional partial observed-only
statistics explicitly labeled. Coverage of published interval labels does not
prove internal completeness of provider aggregates. Direct native aggregates
remain preferred. Separate paired wind direction statistics excludes calm
and uses explicitly selected circular weighting. No silent sample-to-mean
conversion. Humidity ratio uses station pressure, not sea-level pressure.
All dimensional conversions have explicit source and target units.

## Analysis gates
Candidate input contracts require observed physical variables at compatible
resolution, station, provider, and coincident physical intervals. Unknown
analyses refuse. Monthly/annual records cannot unlock hourly profiles, wind
roses, facade calculations, psychrometric distributions or overheating hours.
Inputs alone do not qualify the corresponding scientific engine. The actual
shared analysis page/diagram admission, UI routing, quality filters, all
provider-specific operator parity and additional climate collections remain
future integration work. No shared production files have been modified.

## Qualification
Eleven additional synthetic test methods and C1/C2/C2A regressions. Independent
live registry workflow reconciles every official dictionary row and samples
three stations at each resolution. Live coverage is not exhaustive over all
stations/archives. Full official parameter schema, missing identifiers,
calendar conventions, archive revision semantics and multi-provider numerical
parity remain blockers until actual evidence exists. No merge or deployment.
