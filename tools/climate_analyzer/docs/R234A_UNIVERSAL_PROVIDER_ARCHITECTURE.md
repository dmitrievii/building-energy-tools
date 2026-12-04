# R2.34A — additive provider and temporal contracts

Status: architecture candidate. No production wiring, no changes to PR #169 or #170, no admission of new data sources.

## Current baseline and migration boundary

GeoSphere 10-minute and hourly transport exists in geosphere.py. The native monthly transport is in geosphere_monthly.py, with source_parity_monthly*, geosphere_monthly_request_surface and source_parity_runtime bindings. Preserve those existing calculation and request paths. Daily and annual native integration is later work. R2.33A's shared browser is the parent branch of this isolated candidate. DWD PR #170 remains separate.

## New contracts

- temporal_contract.py: one immutable registry for 10-minute, hourly, daily, monthly and annual resolution. Calendar durations are never represented by fixed 30-day or 365-day physical periods. Calendar bounds are computed only when the actual provider convention is documented. UTC elapsed duration is calculated between aware endpoints. DST ambiguity fails closed.
- ObservationTime separates raw reference, normalized reference, role, start/end and evidence. Unknown bounds remain unknown. A display-hour approximation must not be used as evidence of physical measurement boundaries.
- provider_contract.py: collection-qualified station keys (provider, collection, resolution, native station ID); optional explicitly verified physical station alias; native variable statistics and canonical mapping evidence; independent levels of archive and actual observed coverage; half-open requests; explicit collection admission and adapter routing.
- Protocol fetch returns the existing CanonicalClimateDataset; no change to the legacy model's fields or calculation results in this stage. Per-variable/per-record time evidence is designed here but not yet bound to the returned dataset. This requires a versioned compatibility envelope in R2.34B.
- No implicit resampling, imputation, unit conversion, quality filtering, scientific capability claims, or provider network access on import.

## Required migration rules

1. Bind existing provider/resolution loaders through explicit adapters; verify exact identity, units, statistics and provenance. Do not equate an archive envelope with valid observations.
2. Keep the existing hourly numerical path and native-monthly engine unchanged until input/output regression parity is demonstrated. Extend the canonical payload with typed per-variable interval/quality metadata without losing raw native columns.
3. Derive higher-level sums, weighted means, extremes, counts and wind statistics only under compatible definitions and completeness policies. Do not derive missing hourly measurements from daily/monthly/annual data. Do not infer mean psychrometric states from averaged input variables as if they were measured averages.
4. Reuse shared request controls, catalogue browser, chart/report/export interfaces and localization. One physical map marker may group multiple collection keys only if provider identity correspondence is verified; do not merge on name or coordinates alone.
5. The existing hourly normalization guard remains intact. Calendar-period datasets must use an appropriate capability route. Missing or unknown coverage, quality or interval semantics may limit that route.
6. Each adapter, each collection, and each variable mapping must be separately qualified. An explicit admission policy is still required: registry.admit is not itself a qualification proof.

## Qualification

Run from tools/climate_analyzer:
    python -m pytest -q tests/test_r234a_universal_contract.py

Then run the full unchanged scientific, source parity, localization, memory and real-browser suites once the parent is admitted and an integration PR is opened. Do not trigger an additional full PR campaign while PRs #169/#170 are being qualified. No tests are asserted passed by this document.

## Remaining stages

B: adapt and reconcile the existing GeoSphere monthly path; versioned dataset metadata and preservation regression.
C: native GeoSphere daily and annual.
D: migrate qualified DWD products and add remaining native resolutions.
E: MeteoSwiss.
F: capability router and unified selection/report behavior.
Q: multinational scientific and production qualification.
