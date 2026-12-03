# R2.33C2C — Extended MeteoSwiss network candidate

Stacked on C2B commit 5cf33d5bbe5af7fb3e3616f7d052ed7a2ccb2fa6; C2A and C2B qualification preserved.

## Sources and scope
Official collection IDs verified in STAC JSON:
- ch.meteoschweiz.ogd-nbcn — homogenized climate series, d/m/y.
- ch.meteoschweiz.ogd-nbcn-precip — homogenized precipitation, m/y. Collection description also mentions d, unlike product documentation; keep d unadmitted until verified.
- ch.meteoschweiz.ogd-smn-precip — automatic precipitation, t/h/d/m/y.
- ch.meteoschweiz.ogd-nime — manual precipitation and snow, d/m/y.
- ch.meteoschweiz.ogd-tot — totalisers, y, October–September hydrological year.

Official product documentation:
https://opendatadocs.meteoswiss.ch/c-climate-data/c1-climate-stations_homogeneous
https://opendatadocs.meteoswiss.ch/c-climate-data/c2-climate-percipitation-stations_homogeneous
https://opendatadocs.meteoswiss.ch/a-data-groundbased/a2-automatic-precipitation-stations
https://opendatadocs.meteoswiss.ch/a-data-groundbased/a5-manual-precipitation-stations
https://opendatadocs.meteoswiss.ch/a-data-groundbased/a6-totaliser-precipitation-stations
https://opendatadocs.meteoswiss.ch/general/download

Approximate active network counts in product documentation differ from STAC
collection descriptions (e.g. automatic precip 100 vs 141; manual 240 vs 270;
totaliser ~60 vs 57). Never hardcode counts; actual station metadata and
published assets are authority for the catalogue. Shared physical locations
may have distinct dataset records.

## Scientific boundaries
Native official files only, no resampling to finer cadence. All source
metadata and codes retained. Dataset-qualified station identity, collection
restricted HTTPS, bounded fetch, checksum where provided, pagination and
archive overlap validation. No raw/homogenized splicing, no fallback between
networks. Now is explicit opt-in. Station metadata, inventory and actual
assets control availability. The common browser remains untouched.

Candidate exact-code mapping is network scoped and requires official metadata
unit, resolution, statistic and inventory agreement. Raw source values are
retained. Unmapped codes, anomalies, percentages, unqualified extrema and
fresh snowfall timing remain refused. Manual snow depth is a state at 06 UTC,
distinct from automatic depth and snowfall. Precipitation is total, not
liquid-only. Native monthly/annual precipitation may be displayed as
provider-published totals, but exact physical bounds are not assumed for
reaggregation. Totaliser raw annual labels are preserved; October–September
year-label convention not yet qualified. Never compare them directly with
January–December totals.

NBCN monthly anomalies use a complete 30-year reference period calculated
from the selected homogenized series, not asserted to be official normals.
Annual trend uses descriptive OLS on native annual NBCN temperature or
precipitation values, default 30 years and full observed-year coverage;
no significance claim, imputation or current incomplete year. Daily
homogenized temperatures have larger uncertainty and are not the preferred
long-term trend source. Independently homogenized extrema may be inconsistent;
do not silently fix or impose an ordering. No inference of hourly conditions.

## Qualification
Nine synthetic test methods. Five independent network audit matrix jobs,
one per new collection, plus numerical tests. All official metadata and STAC
items are enumerated by the workflow; payload probes at up to two stations
per resolution, NOT every station/archive. Actual CSV headers, code mappings,
units, inventory, annual labels, flags and completeness are not yet qualified.
Direct CSV download failed in the local environment. No claim of live PASS.
No shared production/UI edits, registration, merge or deployment.
Tower, soil moisture, visual observations, normals and gridded datasets are
outside this stage and not silently treated as station observations.
