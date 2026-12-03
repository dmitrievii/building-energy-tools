# R2.34C-Q — scientific qualification receipt

Status: partial qualification. The new calendar arithmetic tests pass locally.
Live metadata, live numerical equivalence, actual-app browser execution and
production admission remain pending. The candidate is stacked on 0905e71;
neither the parent nor either R2.33 PR is modified.

## Evidence and operator authority
Official descriptions:
- https://data.hub.geosphere.at/en/dataset/klima-v2-1d
- https://data.hub.geosphere.at/en/dataset/klima-v2-1y
- https://data.hub.geosphere.at/en/dataset/klima-v2-1m

Daily parameter hints use the independently published metadata mirror:
https://zamg-explorer.legner.me/klima-v2-1d/parameters/
The mirror lists 130 parameter/flag fields. The 19 explicit hints in
calendar_semantics.py are candidate classifications, not new canonical
mappings. A live parameter name/unit match is necessary but not sufficient
for equivalence. Annual and monthly parameter rules are not inferred from
daily IDs. All census entries remain scientifically unadmitted.

Calendar reductions require complete reference-label partitions. A null,
absent or nonfinite record cannot be zero-filled. Weights must be explicit.
An event count requires binary indicators. Categorical and paired event
attributes cannot be blindly reduced. The diagnostic comparison never marks
numerical agreement as provider equivalence without separately supplied
evidence of identity, units, observation windows, quality treatment,
weighting and rounding. The explicit evidence argument is a caller
assertion, not an automated proof. The provider-native values are unchanged.

The 21 deterministic tests passed on Python 3.13.5. Both local files were
verified against the GitHub blob IDs:
- calendar_conservation.py: e0862923b767ee9a657d35130dc8e0d6aea6ae84
- test_r234cq_calendar_conservation.py: a8afe7e31a0bd384660fabbb5cb697c2cdfe6145

## Live evidence and browser qualification
The live census script captures the decoded metadata snapshot, hash,
all fields, native station identities, source URLs and CSV data for daily,
monthly and annual precipitation. Default station 105 and year 2024 are
research sampling choices, not independently confirmed live witnesses.
Comparisons of rr [mm] are diagnostic residuals only; missing data are
reported and no scientific parity tolerance is invented.

The browser script checks the shared actual-app map, station receipt,
yellow highlight lifecycle, native date/year controls, Daily/Annual
switching and EN/DE locale persistence. It does not claim measurement-load,
full four-language, report/export or performance parity. These are still
production admission requirements. The new native request route remains
opt-in. A new raw-source guard rejects nonnumeric tokens that would otherwise
be silently coerced to missing values; typed categorical/time preservation
is still incomplete.

The official API and GitHub repository clone could not be reached from the
local execution environment (DNS). Local scientific tests use synthetic
records, not observations. The committed isolated workflow defines contracts,
live census and real-app browser jobs. A workflow run must be observed and
its results reviewed before any PASS is asserted for those jobs.

## Commands
From tools/climate_analyzer:
    python -m pytest -q tests/test_r234cq_calendar_conservation.py
    python -m scripts.r234cq_census --station 105 --year 2024
The browser candidate requires IGE_R234C_NATIVE_CALENDAR=1,
IGE_R234B_UNIVERSAL_GEOSPHERE=1, Streamlit on port 8513 and Chrome/Playwright.

No production merge/deployment. Do not remove the legacy compatibility
wrappers or add more admitted providers until the parent and these gates
have been qualified.
