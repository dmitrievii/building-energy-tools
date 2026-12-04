# R2.33C2A — SwissMetNet full source audit candidate

Authority: https://opendatadocs.meteoswiss.ch/general/download ,
https://opendatadocs.meteoswiss.ch/a-data-groundbased/a1-automatic-weather-stations ,
https://opendatadocs.meteoswiss.ch/general/faq .
Official collection: https://data.geo.admin.ch/api/stac/v1/collections/ch.meteoschweiz.ogd-smn .
Collection JSON and three official metadata URLs verified; CSV bytes unavailable in local environment (DNS). Live CI must establish actual schemas. No claim of completed scientific qualification.

Native transport t/h/d/m/y, UTC reference timestamps, CSV shape and duplicate-header checks, native calendar alignment, optional now assets and explicit source lifecycle. Preserve nonnumeric columns and identifiable flag strings. Audit original string tokens separately before conversion. Date windows are reference-time requests; no implied full interval coverage. Deduplicate identical overlaps; refuse conflicting revisions. Daily ordinary and precipitation/snow intervals separate; monthly and yearly use calendar boundaries. Instantaneous sample statistics do not automatically represent interval averages.

Audit retrieves all official station, parameter and inventory rows and compares SHA256 with STAC multihash; enumerates every paginated item and asset. Reports complete dictionary records and inventory, candidate mapping coverage, units, datatype, precision, resolution and unknown identifiers. Actual schema names remain provisional until live CI. Archive payload checks are bounded to up to three stations for each published resolution/lifecycle combination, NOT every archive or measurement. Evidence records raw column names, missing counts, numeric/nonnumeric counts, potential quality columns and sample tokens; unknown fields are blockers for review. No invented provider quality codes. MeteoSwiss normally manually checks observations after five days, with delayed daily/monthly precipitation review; automatic snow is not an official snow series. Age and lifecycle never prove a specific value was approved. Further semantic and type validation requires C2B.

C1/C2 regressions and six additional synthetic C2A test methods in dedicated workflow. Current candidate not registered; shared files and DWD unaffected. Native transport for all resolutions does not imply canonical scientific mapping or chart availability for all parameters. Additional NBCN/precipitation networks remain C2C. No merge or deployment.
