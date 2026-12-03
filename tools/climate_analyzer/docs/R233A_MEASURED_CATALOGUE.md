# R2.33A — Unified Measured Climate catalogue

## Scope and user decision
One Measured Climate source, no national-provider tabs. The common station search row is shared with Find Climate (and comparison EPW acquisition). Country and dataset filters select admitted official station records; city navigation never restricts the catalogue geographically. Station selection is provider-qualified. Austrian GeoSphere remains the only production-admitted measured provider in this stage. DWD and MeteoSwiss are not registered or exposed as fake or disabled stations.

## Compatibility
The internal GeoSphere source value and autocomplete/map namespace are retained deliberately to preserve established session and browser contracts. EN/DE/ES/RU visible labels are changed. Native resource selection (10-minute, hourly, monthly) remains before the station browser because the current mature GeoSphere loaders select their official metadata resource before rendering the map. This is observation resolution, not a separate national-provider tab. The selected native provider ID is mirrored only after resolving the admitted provider-qualified ID. Monthly fallback receives the actual admitted native IDs, including explicit empty results, so excluded stations cannot become fallback requests. Existing measurement adapters, temporal conventions, quality flags, provenance, request bounds, and scientific engines are unchanged.

## Implementation boundary
Shared search/filter row and existing HF2A persistent map engine. Normalized catalogue includes station_group_id, provider, country (ISO alpha-3), dataset, region and native station_id. Provider registry fails closed on unknown provider or duplicate local ID. Exact same native ID in different providers yields distinct station choices. No synthetic data enter the catalogue. Synthetic metadata is used only in unit tests to prove identity isolation.

## Qualification
New unit contracts cover admission, filters, provider collision, exact ID, city navigation, monthly fallback and localized label. Existing browser run checks real Austrian metadata, unrestricted catalogue, filters and existing draft isolation/selection highlight lifecycle. Established real-provider request/browser tests are reconciled with the new visible heading; provider attribution remains GeoSphere Austria. Full regression and production/cloud admission are mandatory. No claim of completed DWD or MeteoSwiss integration.

## Next stages
R2.33B — DWD official catalogue, metadata and product capability census; R2.33C — measured DWD adapter; R2.33D/E — MeteoSwiss official catalogue and adapter. Once admitted, the catalogue will contain all providers simultaneously; the selected provider determines the measurement controls.
