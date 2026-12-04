# R2.33C-Q — actual source-schema recovery and qualification

Parent 494e5cb75c4ceeff059d994dc340324f960e4d98; retain the existing Q0 HF1 evidence branch as canonical Swiss candidate. No production registration, merge or deployment.
Reviewed actual CI logs from C2A (47090525332) and C2C (47091778786). C2A numerical contract passed; official source audit failed because actual metadata headers include parameter_decimals. C2C numerical contract passed; five network jobs failed. NBCN, NBCN-precip, NIME, TOT had 29/46/269/57 admitted catalogue records respectively, and their sampled archives stopped at inventory schema: data_till. SMN-precip stopped at station ID validation. The official automatic precipitation documentation specifies three-letter station IDs (https://opendatadocs.meteoswiss.ch/a-data-groundbased/a2-automatic-precipitation-stations), so do not generalize identity without actual source evidence.

Changes:
- Recognize actual official parameter_decimals and data_till headers alongside older documented aliases, maintaining ambiguous-schema refusal.
- Persist all three network metadata receipts before normalizing station IDs; log the offending station ID safely; retain enumerated STAC evidence during traversal.
- Regression fixtures use actual header spellings and verify ambiguous aliases and metadata capture on identity failure.
- Activate C2A, C2B, C2C source workflows on push to Q0 branch, retaining their original strict admission predicates. Additional independent all-Swiss numerical matrix on 3.12/3.14 and full regression on 3.14.

Remaining: unknown/mismatched official parameters, inventory date semantics, actual archive schemas/quality columns, SMN-precip station identity, native cross-resolution equivalence, shared browser and production admission. Do not equate catalogue enumeration, raw-source support or a partial registry with scientific admission. No qualification results for this new commit yet.
