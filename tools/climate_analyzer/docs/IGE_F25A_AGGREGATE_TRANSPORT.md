# IGE F2.5A — Multi-year transport qualification

Status: experimental qualification only; production remains on original annual NCSS.

## Source and transport decision

- NASA NCCS THREDDS and AWS S3 are official NEX-GDDP-CMIP6 distribution channels:
  https://nccs.smce.nasa.gov/data-collections/nex-gddp-cmip6/
- Annual direct NCSS and annual OPeNDAP/S3 alone cannot reduce the number of source files.
  A multi-file client library is not a server-side aggregation.
- Google Earth Engine's public catalog declares versions 1.0–1.2, only SSP245 and
  SSP585, and duplicate final days for CanESM5 in leap years:
  https://developers.google.com/earth-engine/datasets/catalog/NASA_GDDP-CMIP6
  It is not admitted as the pinned v2.0 no-leap source.
- NASA POWER projection provides multi-year and multi-variable requests, but its
  published model list omits CanESM5, starts in 2015, and lacks SSP585:
  https://power.larc.nasa.gov/docs/services/api/projection/
  It is not an equivalent substitute.

## Measured admission

For the default windows, 297 annual point requests plus 18 catalog requests
are the baseline; the candidate needs 18 multi-year point requests plus 18
catalog requests (potential 315 -> 36, not a measured improvement). A reference
window crossing 2015 is split into the historical and selected SSP branches.
Noncontiguous spans are never merged.

The runner requires an unambiguous versioned aggregate path actually listed in
each original catalog. It then uses the real NCSS endpoint and checks the
identical nearest grid, calendar, complete 365-day years, physical ranges,
units and time ordering. It compares all 108,405 daily variable values,
the temperature midrange identity, all 12 monthly signals and their full
temperature distributions exactly, with four workers in each uncached lane.
Both lanes use the same catalog; server-side cache state is not controlled.
A faster lane with exact values qualifies only for the tested request; there
is no automatic production switch. No aggregate candidate or network failure
is a negative/unresolved qualification, not evidence of equivalence.

The live workflow retains exact response bodies by SHA-256, requested and
final URLs, application HTTP attempt counts (redirects are not counted as
new application attempts), elapsed times and a machine-readable report.
The workflow is run on relevant pushes and can be dispatched manually.
The initial local Graz probe received HTTP 503 at catalog acquisition, so
neither server aggregate existence nor speed was established locally.

Run from tools/climate_analyzer:

    python scripts/ige_f25a_transport_benchmark.py --city Graz --output transport-evidence --require-qualified

The strict option exits nonzero on any nonqualified result. The reporting
workflow omits this option so a negative provider result still publishes its
evidence; its green execution status alone does not establish admission.
