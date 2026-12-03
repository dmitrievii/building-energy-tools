# R2.34B — GeoSphere universal binding candidate

## Scope and usage

The R2.34A branch is extended in isolation, not merged and not enabled in the
Streamlit application. No new data source or daily/annual collection is admitted.
Existing app, provider transport, monthly runtime wrappers and scientific engines
are unchanged. The candidate binds the three existing GeoSphere resources using
one explicit adapter instead of adding new Streamlit monkey patches.

```python
from epw_climate_analyzer.geosphere_provider import GeoSphereAdapter, COLLECTIONS
from epw_climate_analyzer.provider_contract import ProviderRegistry, StationKey, ObservationRequest
from datetime import datetime, timezone

registry = ProviderRegistry()
adapter = GeoSphereAdapter()
registry.register(adapter)
# Candidate/test admission only, not a production decision.
key = COLLECTIONS[2]
registry.admit(key)
# Consult adapter.stations(key), variables(station) and coverage(station) first.
# Construct an ObservationRequest with a verified native station ID, explicit
# native parameter IDs, selected flag IDs and a half-open aligned UTC range.
# registry.fetch_bound(request) returns the existing CanonicalClimateDataset
# plus a versioned typed metadata sidecar; registry.fetch(request) returns
# the unmodified legacy dataset only.
```

## Preservation contract

- Fixed-cadence resources reuse the bounded station transport, provider field
  conversions, canonical builder, and trim_empty_measured_edges. Native field
  selection avoids ambiguous canonical aliases. Quality flags are explicit in
  the request rather than read from Streamlit global session state.
- Monthly data use fetch_monthly_dataset directly, preserving provider-native
  columns, flags, batching, all-empty edge trimming, and existing monthly
  alias/analysis engines. The 43200-minute legacy field is deliberately retained
  for compatibility; the new resolution key is MONTHLY, and calendar-label bounds
  are calculated from the actual calendar, never from that nominal value.
- New requests use aligned half-open UTC ranges, converted to the legacy
  inclusive minute-resolution API by subtracting one minute from the exclusive
  end. Monthly requests require complete calendar months. Existing arbitrary
  legacy monthly UI date selections are not migrated yet.
- The sidecar stores field identity, original unit, statistic/legacy mapping,
  output column, quality column, request and collection identity. Unknown
  interval boundaries remain unknown. Calendar-label bounds are NOT verified
  measurement bounds. The legacy loader normalizes timestamp strings to UTC;
  original source strings are not recoverable through this binding.
- Station validity dates remain available in raw metadata, not extrapolated to
  per-parameter coverage. No new quality filtering or imputation.
- Existing legacy mapping of precipitation and other ambiguous variables is
  preserved for numerical parity; preservation is not new scientific evidence
  about total vs liquid precipitation or measurement semantics.

## Qualification

Run from tools/climate_analyzer:
    python -m pytest -q tests/test_r234a_universal_contract.py tests/test_r234b_geosphere_binding.py

The new tests exercise the real legacy fixed-cadence and monthly numerical
builders with synthetic provider frames and mocked network transfer, including
exact dataframe comparison, attrs, units, missing values, flags, edge trimming,
and monthly alias parity. Test cases do not constitute live observations or
production qualification. No execution result is recorded in this document.

## Remaining migration blockers

1. Connect the shared catalogue browser and request controls to the new registry
   behind a qualification switch, with equivalent default selections, progress,
   localization, cache lifecycle, failure isolation and source activation.
2. Eliminate the legacy runtime wrapper chain only after browser and numerical
   parity. Construction of the candidate still calls existing idempotent
   process-global resource registration helpers for the hourly field overlay
   and monthly resource. No new global wrapper is installed.
3. The existing provider response parser can accept a sole feature even when
   its returned station ID is absent/mismatched; this candidate checks requested
   metadata identity and canonical output identity, not independently captured
   raw response identity. Strict response provenance/identity qualification is
   needed before admission. Original per-record reference labels, independently
   verified measurement intervals, and variable-specific time regimes require
   additional transport evidence.
4. Full scientific regression, real archive comparison and browser/cloud
   qualification are pending. Do not merge or deploy this candidate solely
   because of fixture parity. Do not alter the currently qualifying R2.33 PRs.

Next: R2.34B-Q (candidate route, live evidence and production migration closure)
before R2.34C native daily and annual integration.
