# R2.34D — DWD universal provider migration

Status: candidate only; not merged or production admitted.

## Parent and source authority

Branch climate-analyzer-r234d-dwd-universal is stacked on isolated R2.34C-Q
commit 6938393ea0494ffcbd3875ef3fefda0cbca9fe5f. No R2.33 or R2.34 parent branch
is changed. The DWD fixed-cadence implementation is imported exactly from
PR #170 commit a9edf2c2737c3ce95455d9fe1966952f6e41402c:

- dwd.py blob 81b28632ad8dc386d0ac9d47e8a422dd75e455e4
- dwd_time.py blob 19d8d758dcc1ebbcde7db5bb7eed5c95d281630f

The R2.33B source-specific 3.12 and 3.14 jobs succeeded; the 3.14 official live
archive gate succeeded. The overall PR is not admitted. Its real-browser gate
failed at "No matching persistent map: 2534". Python 3.14 and standard CI both
reported seven failures, 1786 passed and 1062 successful subtests: shared
catalogue and shell assertions inherited from R2.33A, cache registry budget,
two real-app plots/downloads regressions, total precipitation palette and
occurrence coverage. Interpretation audit and Cloud also failed. The complete
prior suite is retained verbatim at qualification/r233b_hf2b_reference.py;
UI-dependent legacy tests are not silently claimed passed in this branch.
The isolated workflow explicitly reruns transport-focused reference cases.
The prior production calculation and precipitation palette/UI changes are NOT
copied wholesale into this branch; they require separate reconciliation.

Official historical products:
https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/kl/historical/
https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/monthly/kl/historical/
https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/annual/kl/historical/

Daily and monthly field definitions use the official v24.3 and v24.03 PDFs:
https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/kl/DESCRIPTION_obsgermany-climate-daily-kl_en.pdf
https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/monthly/kl/DESCRIPTION_obsgermany-climate-monthly-kl_en.pdf
Annual schema identity is supported by DWD's published annual time-series
overviews and the archived product example at:
https://bildungsserver.hamburg.de/resource/blob/755378/625a73be815019d1280cedae2d7613ad/dwd-stationsdaten-visualisierung-data.pdf
An official annual format PDF was not found in the current directory; annual
non-temperature units and detailed quality group associations remain unreviewed.
The source registry includes 14 daily, 11 monthly and 11 annual fields.
KL products do not exhaust all DWD archives: separate daily solar, precipitation,
indices and other specialist products are outside this stage.

## Architecture and candidate runtime

DWDProviderAdapter registers five collection keys. Fixed cadence uses the
original archive transport, time rules, unit conversions and numerical
dataset builder. Native calendar products use strict archive identity, bounded
official historical ZIP transfer, semicolon data parsing and actual date
labels. Original dates, QN columns, archive SHA-256, native units, statistic
identity and missing values are retained. The parser refuses conflicting
overlap and duplicate calendar records. An archive envelope is not proof of
numeric or quality-controlled coverage of an individual variable.

Calendar labels are represented as UTC index coordinates for compatibility,
not asserted UTC measurement windows. The annual/monthly nominal minute
values are compatibility metadata only. Numeric coverage counts true periods.
Partial declared date spans are marked, never promoted to complete physical
measurement intervals. Report-level quality codes remain intact, without
interpreting the latest historical QN as a per-value correction or homogenization.

Candidate UI activation: IGE_R234D_DWD_UNIVERSAL=1. The existing Measured
Climate search, countries/datasets filters and station map are retained.
The station determines provider routing; a station-specific DWD selector
offers only collections with retrieved metadata/archive availability. DWD
collection failures are isolated from one another and from GeoSphere.
For fixed cadence, failure of a product within the old catalogue loader may
still exclude that entire resolution. Calendar dates are normalized to
calendar labels and the actual requested envelope is displayed before load.
No additional provider tab is created. The existing GeoSphere resource selector
still precedes the shared browser; complete selector consolidation remains
pending. Current station coordinates may differ across products and historical
epochs, and are not treated as proof of physical station homogeneity.

Native diagnostics are shared with the GeoSphere calendar candidate. All DWD
loads initially expose native time series, coverage, quality data and CSV
only. DWD fixed-cadence physical analysis and approximate ST solar-time
coupling are not admitted by this migration. No hourly reconstruction,
automatic precipitation-liquid alias, wind-force conversion or unreviewed
cross-resolution aggregation is allowed. Existing hourly and monthly GeoSphere
calculation engines are unchanged. Cache budget, selector lifecycle,
localization, actual UI load/export and real-browser map qualification
remain admission gates.

## Executed evidence

Python 3.13.5: 7/7 local native KL tests and 5/5 subtests PASS.
Both tested files verified against Git blobs:
dwd_calendar.py d500ef9d85ce64a828bec2b7bece2b4a804ed05d
test_r234d_calendar.py 30d196b0fa99d5166aa3ea6c24ad1eb2307ed89d

Full repository and live DWD endpoints are inaccessible locally due to DNS.
The new adapter exact fixed-cadence fixture comparisons and three official
KL archive schema/value gates are implemented but not executed. The live
gate uses documented station 00044, 2024, all registry fields, and independently
replays the captured product text to check selected native numeric values.
No complete station-variable census, actual cross-resolution numerical parity,
full scientific regression, or browser PASS is claimed.

Next: R2.34D-Q — DWD migration qualification, live KL schema/annual units,
calendar conservation audit, inherited palette/cache regression closure and
shared-browser admission. No deployment until the parent and candidate gates pass.
