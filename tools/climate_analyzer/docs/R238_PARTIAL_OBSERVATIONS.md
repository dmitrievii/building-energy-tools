# R2.38 — Universal Partial Observation Admission

Root cause: DWD fixed-cadence loader formerly rejected a whole request if any
requested column lacked observations. Retain all requested fields on the union
of actual source labels; fill only absent columns with NaN, never insert times,
zeros, or interpolate. Still reject all-empty numeric requests and incorrect
source identity, malformed mandatory archive schema and conflicting overlaps.

DWD native KL calendar and GeoSphere already support independent observations.
All three ordinary production loaders now attach an independent coverage
receipt, excluding QC and derived quantities. MeteoSwiss permits an inventory-
and dictionary-admitted variable absent from otherwise valid returned archives;
raw native nonnumeric data remain separate from numerical analysis admission.
Mixed MeteoSwiss archive schemas still fail closed: no unverified schema
reconciliation or transport-error suppression in this release.

Coverage denominator is the entire requested native reference-label envelope
(leap years and true calendar months/years); no dense index allocation, no
physical interval or quality claim. Hydrological partial-year denominator is
unknown. Distinguish missing column, no observations, partial and complete.
Persistent receipt is shown on Overview/Data Quality, partial missing-variable
warnings on analysis routes and comparison slots. Existing strict comparisons
and coincident-input scientific operators remain unchanged.

Fixture tests use actual DWD ZIP parsers, GeoSphere existing builders and
MeteoSwiss CSV route with synthetic official-schema observations. All 15
provider-resolution paths targeted; real live provider and full regression
qualification retain HF2 gates. No live claim until CI passes. No merge.
