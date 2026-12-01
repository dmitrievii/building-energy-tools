# FINAL HF5B — partial recovery, qualification pending

HF5A baseline `9995c62`: 77 full-suite failures on both Python 3.12 and 3.14; 62 interpretation mismatches (including 30 illuminance, 20 sky patches); integrated browser download expected `epw_coldest_days.csv` but received a hash-derived filename.

This increment prevents Overview download clicks from triggering a full application rerun (`on_click="ignore"`); exact browser filenames and CSV content parity remain mandatory and must be retested. Migrates seven default-English AppTest source selector call sites to the locale-specific frontend key and asserts the resulting canonical value. Installs the missing `pdftotext` dependency (`poppler-utils`) in all three full-regression CI environments. No test cases removed, no numerical tolerances or frozen baseline changes.

Open: exact CSV runtime proof, remaining legacy contracts and runtime failures, illuminance numeric failure, interpretation parity, full palette audit and Cloud admission. This is a partial implementation, not production admission. No merge/deploy.
