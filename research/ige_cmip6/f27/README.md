# IGE F2.7 — Quick temperature morphing

## Release boundary

**Database population: 0 independently acquired Copernicus cells.** The
production Quick route defaults to a visible coverage gate; Advanced F2.6B
remains selectable and unchanged. No NASA fallback occurs inside Quick.
No synthetic grid is installed in production. The user must install a verified
Atlas dataset and its manifest pins before Quick can produce a projection.

Source: Copernicus Climate Change Service (C3S), *Gridded monthly climate
projection dataset underpinning the Copernicus Interactive Climate Atlas*,
DOI 10.24381/cds.h35hb680, https://cds.climate.copernicus.eu/datasets/multi-origin-c3s-atlas
(CC BY 4.0 as indicated by the catalogue; confirm the actual downloaded
product version and terms before redistribution). Contains modified Copernicus
Climate Change Service information when populated. No downloaded data currently
included. The official CDS original NetCDF download was not available in the
restricted execution environment; credentials/data receipt were not provided.
EPW Insights has precomputed Atlas-derived tiles but its repository is AGPL-3.0
and no separately licensed data release was established. No files or code from
that repository have been incorporated into this MIT repository.

## Offline build

Download official original CMIP6 monthly mean tas netCDF, historical 1995–2014
and matching source/model/member SSP files covering 2021–2040, 2041–2060,
2081–2100. The importer accepts a regular global 1-degree latitude/longitude
grid, documented monthly mean cell methods, complete monthly time bounds,
same model and member, and SHA-256 receipts. It rejects missing months, changing
grid, partial month bounds, mismatched model/experiment and unknown units.
Actual Atlas file-layout compatibility still requires qualification; the
importer deliberately rejects undocumented identities and semantics rather
than guessing. No ensemble is implied by a single source/model/member.

Example receipt structure (placeholders, not real source evidence):

```json
{"doi":"10.24381/cds.h35hb680","license":"CC-BY-4.0","dataset_version":"<actual version>","model":"<source_id>","member":"<variant_label>","historical":{"path":"historical.nc","sha256":"<actual SHA>"},"future":{"ssp245":{"path":"ssp245.nc","sha256":"<actual SHA>"}}}
```

From tools/climate_analyzer after installing requirements-offline-cmip6.txt:
`PYTHONPATH=. python scripts/ige_f27_atlas.py receipts.json /persistent/atlas`.
Repeat with matching scenario files. Configure `IGE_F27_ATLAS_DIR` and
`IGE_F27_ATLAS_MANIFESTS` (JSON map from scenario/period, e.g.
`ssp245/2050`, to the actual emitted manifest SHA-256).
Store immutable tiles and manifest pins on deployment storage. Missing
nearest cells fail closed; no extrapolation from other cells. Equal-year
monthly means; delta in K. Source arrays are not retained in the runtime store;
retain original NetCDF and receipts separately for independent reproduction.

At 180 x 360 global cells, 12 months and 12 scenario/period combinations,
uncompressed float64 delta values total 74,649,600 bytes (~71.2 MiB), plus
tile headers/manifests. Source NetCDF acquisition is much larger and depends on
model/member and compression. Actual data coverage is not qualified.

## Scientific scope

The historical hourly pattern is retained. Apply additive monthly mean
temperature delta; within-day range is unchanged. The admitted water RH remains
constant; dew point and q are recomputed with the same liquid water curve
and declared pressure contract. Uploaded co-located pressure is unchanged.
Source year labels, month/day/hour/minute and non-morphed raw columns are
preserved, including original liquid precipitation depth and duration.
Historical ground temperature/design/typical-extreme headers are omitted,
not presented as projected values. Full original EPW plus signal, quality and
hash manifest are exported. No new humidity, rainfall, solar radiation, wind,
snow, extremes or climate-normal estimate is asserted. An EPW with a different
or undocumented reference period is only a weather pattern and the transfer
does not establish the model baseline as that EPW's normal.

## Evidence

Local exact retained Graz TMYx fixture: 8760 records; uniform minute 0;
989.3 mm annual rain unchanged. Three numerical/storage tests passed from
the lightweight executor, using **synthetic deltas** only. The test grid
contains 64,799 complete synthetic cells and one deliberately missing cell;
it is not a real global observation or projection. Measured local morph plus
full EPW serialization/readback approximately 0.33 seconds; excludes source
acquisition and full application integration. CI separately exercises
application and UI.
