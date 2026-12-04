# R2.33C-Q0 — Partial source evidence and independent numerical closure

Base C2C e4e71c7eec9ef11c77c3215ada05505e04bd54bf. Q0 is intentionally kept
on a separate branch without a PR while the frozen C2A/B/C jobs are queued.

## Actual independent numerical evidence (2026-12-03)
Python local environment pandas 2.2.3 / NumPy 2.3.5. Network DNS blocked both
GitHub raw and MeteoSwiss CSV. Connector source excerpts manually transferred
and matched FNV-1a fingerprints before testing. These are isolated synthetic
probes with selected imports/dependencies and a subset of the capability rules,
not a repository checkout or full pytest qualification.

Before fixes:
- Q0-01 missing latitude accepted (nullable pandas Boolean .all skips NA).
- Q0-02 conflicting missing versus populated string/flag accepted in overlap
  (nullable comparison .all skips NA), silent loss of revised value.
- Q0-03 mixed collection input accepted by scientific capability when station,
  provider and resolution coincide.

Fixed in Q0 commits 6e9b073 / e0e58f5 / 679c24e:
- station validity treats NA as false; rejects blank names;
- archive merge checks column schema, collection/kind/calendar identity and
  explicit missing-safe equality;
- scientific and wind pairing checks source identity including network,
  series kind and calendar, and rejects missing primary identity.

After fixes: 46/46 isolated synthetic probes passed. Source excerpt fingerprints
(32-bit FNV-1a on function source, trailing whitespace removed):
parse_stations 53abbf27; merge_native 3eb3480d; capability 26d85bdc;
wind_direction_statistics bf43ff10; convert_physical ba1f029d;
irradiation bccd62a6; humidity_ratio 45c12b40; circular_mean 5b855eb6;
_bucket 9203dd3; calendar_aggregate c5c3ddf3; native_bounds 9547134e;
_series 43398f41; monthly_anomalies 3a13bb8c; annual_trend fe383f7c.
17 station/archive/identity cases, 10 unit/wind/psychrometric cases,
9 native temporal cases, 5 calendar cases and 5 NBCN long-term cases.
Five new repository regression test methods added; not yet executed in full
repo. Existing 38 dedicated C1/C2/C2A/B/C test methods remain pending.

## Official evidence and unresolved gates
Official SMN collection JSON retrieved 2026-12-03; lists all three metadata
assets and SHA256 multihash. Official download docs confirm semicolon,
Windows-1252, decimal dot, UTC, dd.mm.yyyy HH:MM and missing cells;
historical/recent/now lifecycle; pre-2018 hourly SYNOP and shifted daily
precipitation interval. Official NBCN and totaliser docs confirm separate
homogenized and hydrological semantics.
URLs:
https://data.geo.admin.ch/api/stac/v1/collections/ch.meteoschweiz.ogd-smn
https://opendatadocs.meteoswiss.ch/general/download
https://opendatadocs.meteoswiss.ch/c-climate-data/c1-climate-stations_homogeneous
https://opendatadocs.meteoswiss.ch/a-data-groundbased/a6-totaliser-precipitation-stations

No real CSV bytes recovered. Source registry completeness, metadata headers,
actual archive item naming and time label conventions, all flags, inventory
window interpretation and cross-provider scientific parity remain unqualified.
C2C intentionally leaves totaliser raw and some official fields unmapped;
a strict all-mapped qualification gate cannot be called a pass until the
remaining codes are classified and their admission resolved. Do not remove
the gate merely to obtain a green CI result. Native aggregate source data
remain authoritative, no invented missing values or quality approval.

At inspection all 39 workflows across three frozen heads nonterminal,
zero evidence artifacts in specialized C2A/B/C runs. Q0 is not production
ready. No merge, deployment, or shared production changes.
