# R2.33C1 SwissMetNet source candidate

Status: implementation candidate; no production registration. Base: R2.33A commit c297d12f1709996cb5095b45c598c81d27e1a759. Sibling DWD PR #170 remains independent.

## Authority
- https://opendatadocs.meteoswiss.ch/a-data-groundbased/a1-automatic-weather-stations
- https://opendatadocs.meteoswiss.ch/general/download
- https://data.geo.admin.ch/api/stac/v1/collections/ch.meteoschweiz.ogd-smn
- Source: MeteoSwiss.

Station metadata: official station abbreviations, names, canton, WGS84 and elevation; retain remaining native metadata. Parameter dictionary and inventory retrieved as source tables, without asserting unverified parameter-specific coverage. STAC asset names discover native historical/recent hourly and monthly files, excluding now. Resolution availability is based on actual published assets, not a hardcoded country-wide assumption. Full per-variable date coverage must be reconciled against inventory and observations in C2.

## Scientific admission rules
- Native hourly and monthly observations only; never generate hourly values from monthly records.
- UTC timestamps retained exactly. Hourly from 2018: interval end. Prior to 2018: SYNOP reference, not interchangeable with regular hourly end. No silent temporal shift or conversion.
- Calendar-month records retain month start; no fixed 30-day assumption. Native monthly statistical semantics must be checked per parameter.
- Blank cells are missing, not zero. Measured zero is retained. No interpolation or fabrication.
- Raw parameters remain native; canonical mapping, unit/aggregation validation, range checks and provenance-aware engineering capability gates belong to C2. In particular distinguish global irradiance from integrated irradiation, station pressure from QNH/QFF, total precipitation from liquid-only, and wind speed from gust. Missing DNI/DHI must not be presented as observations.
- For long-term trends, homogenized NBCN series are a separate future dataset, not silently mixed with SwissMetNet.
- HTTPS official collection only, no redirects, bounded response size and bounded STAC pagination. No fallback to a different station.

## Qualification
Offline tests cover metadata, provider-local identity and existing shared catalogue contract through injected candidate registration, asset matching and hostile URL rejection, leap-month semantics, UTC, missing/zero and wrong-station/duplicate timestamp rejection.
Dedicated live workflow retrieves official metadata and samples BER, LUG, DAV at both native resolutions; record evidence with ranges, parameter columns and counts. These are sample probes, not exhaustive station qualification. Do not claim PASS before actual results. Historical and recent cross-file reconciliation, full inventory interpretation, canonical variables, browser and GeoSphere/DWD regressions remain pending.

## Parallel ownership
Only the new adapter, dedicated tests, workflow and this document may change during C1. No modification of app.py, climate_model.py, historical_capabilities.py, measured_catalogue.py, shared search, or existing GeoSphere/DWD files. C2/C3 must coordinate integration after common contracts stabilize. No deployment or merge authorized by C1.
