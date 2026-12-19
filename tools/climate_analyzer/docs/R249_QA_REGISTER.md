# R2.49 QA disposition register

Baseline: 32d6121. This is an open register, not a closure certificate. Preserve existing scientific semantics unless independently disproved. Cumulative D5 baseline 01bd300: 22/22 workflows passed. Individual finding closure requires traceable evidence; CI success is not a blanket disposition.

| ID | Subject | Engineering disposition | Evidence status |
|---|---|---|---|
| 1 | Source terminology | Verify and correct only if deficient | Open |
| 2 | Thousands separators | Verify and correct only if deficient | Open |
| 3 | TMY chronology | Verify and correct only if deficient | Open |
| 4 | Tropical night definition | Verify and correct only if deficient | Open |
| 5 | Temperature ranges | Verify and correct only if deficient | Open |
| 6 | Extreme-day labels | Verify and correct only if deficient | Open |
| 7 | Dataset identity | Verify and correct only if deficient | Open |
| 8 | Negative zero | Verify and correct only if deficient | Open |
| 9 | Month wording | Verify and correct only if deficient | Open |
| 10 | Wind classification | Verify and correct only if deficient | Partial evidence: Wind class partition and circular direction reference (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 11 | Degree methodologies | Preserve convention; clarify where necessary | Partial evidence: Independent degree reference and cross-resolution degree-hour conservation; retain indoor-reference convention (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 12 | Number formatting | Verify and correct only if deficient | Open |
| 13 | UTCI assumptions | Alternative solution; preserve functionality | Partial evidence: UTCI reference and domain; retain functionality (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 14 | Provider list | Verify and correct only if deficient | Open |
| 15 | Method identifiers | Preserve convention; clarify where necessary | Open |
| 16 | Validation claims | Alternative solution; preserve functionality | Open |
| 17 | Future climate identifiers | Verify and correct only if deficient | Open |
| 18 | Seasonal definitions | Preserve convention; clarify where necessary | Open |
| 19 | Extreme-day ranking | Verify and correct only if deficient | Open |
| 20 | Ground-temperature modes | Verify and correct only if deficient | Open |
| 21 | Ground chronology | Verify and correct only if deficient | Open |
| 22 | Table fields | Verify and correct only if deficient | Open |
| 23 | GIF units | Verify and correct only if deficient | Open |
| 24 | Heatmap interpretation | Verify and correct only if deficient | Open |
| 25 | Circular contrast | Alternative solution; preserve functionality | Partial evidence: Circular direction reference; visual contrast still open (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 26 | Duration legend | Verify and correct only if deficient | Open |
| 27 | WebGL | Alternative solution; preserve functionality | Open |
| 28 | Month labels | Verify and correct only if deficient | Open |
| 29 | Occurrence wording | Verify and correct only if deficient | Open |
| 30 | Variability overlays | Preserve convention; clarify where necessary | Open |
| 31 | Daily profiles | Verify and correct only if deficient | Open |
| 32 | Wet-bulb provenance | Verify and correct only if deficient | Open |
| 33 | Day ticks | Verify and correct only if deficient | Open |
| 34 | Seasonal amplitude | Preserve convention; clarify where necessary | Open |
| 35 | Annual marker | Verify and correct only if deficient | Open |
| 36 | Date formatting | Verify and correct only if deficient | Open |
| 37 | Threshold titles | Verify and correct only if deficient | Open |
| 38 | Night eligibility | Verify and correct only if deficient | Partial evidence: Night threshold eligible population (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 39 | Cooling defaults | Preserve convention; clarify where necessary | Baseline source inspected; live verification pending |
| 40 | Aggregation control | Verify and correct only if deficient | Baseline source inspected; live verification pending |
| 41 | Event units | Verify and correct only if deficient | Partial evidence: Event duration and severity conservation; display units still open (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 42 | Ranking headings | Verify and correct only if deficient | Partial evidence: Distinct event metric ranking and chronological ties; headings still open (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 43 | Band geometry | Verify and correct only if deficient | Open |
| 44 | Humidity terminology | Verify and correct only if deficient | Open |
| 45 | Precision | Verify and correct only if deficient | Open |
| 46 | Pressure units | Preserve convention; clarify where necessary | Open |
| 47 | Occurrence descriptions | Verify and correct only if deficient | Open |
| 48 | Season abbreviations | Preserve convention; clarify where necessary | Open |
| 49 | Psychrometric notation | Preserve convention; clarify where necessary | Open |
| 50 | Legend clipping | Alternative solution; preserve functionality | Open |
| 51 | Negative enthalpy | Alternative solution; preserve functionality | Open |
| 52 | Development wording | Verify and correct only if deficient | Open |
| 53 | Overlay interpretation | Verify and correct only if deficient | Open |
| 54 | WebGL psychrometrics | Alternative solution; preserve functionality | Open |
| 55 | Zone overlaps | Verify and correct only if deficient | Partial evidence: Probability denominator and disjoint mass tests; overlapping zone UI still open (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 56 | Moisture titles | Verify and correct only if deficient | Open |
| 57 | RH inequalities | Preserve convention; clarify where necessary | Open |
| 58 | Moisture units | Verify and correct only if deficient | Open |
| 59 | Moisture duration | Verify and correct only if deficient | Partial evidence: Weighted probability and missing exposure references; moisture UI still open (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 60 | Raw variables | Verify and correct only if deficient | Open |
| 61 | Probability terminology | Verify and correct only if deficient | Partial evidence: Probability denominator and weighted conditional probability (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 62 | Condensation | Preserve convention; clarify where necessary | Partial evidence: Saturation margin and surface saturation boundary; retain equality as saturation (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 63 | Event tables | Verify and correct only if deficient | Partial evidence: Event CSV provenance; empty exports still open (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 64 | Event timeline | Verify and correct only if deficient | Partial evidence: Event gaps and civil-day continuity; visual timeline still open (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 65 | Severity | Verify and correct only if deficient | Partial evidence: Integrated excess and cross-resolution severity conservation (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 66 | Histogram | Preserve convention; clarify where necessary | Partial evidence: Joint probability mass reference; histogram-specific display still open (test_r249a_scientific_contracts.py; green baseline 01bd300) |
| 67 | Surface moisture | Verify and correct only if deficient | Partial evidence: Surface saturation boundary and four-locale operands; sensitivity wording still open (test_r249a_scientific_contracts.py; green baseline 01bd300) |


## R2.49E admission gate

Verified cumulative baseline: 01bd3002bf9313375dfa4d4ba20f06cac1bcad8a (22/22 workflows successful).

| Residual scope | Required evidence | Status |
|---|---|---|
| D2 statistical consumers | Passive strategy eligibility, interannual weighting and historical wrapper inventory | Open |
| D3 temporal operators | Optimized/canonical parity and explicit variable-duration support or documented exclusion | Open |
| D4 event export | Empty-event provenance and severity units by quantity | Open |
| D5 localization | Central translation catalogue and four-locale semantic/browser evidence | Open |
| Original QA 1–67 | Individual source, correction or justified preservation, and test/visual evidence | Open |
| Production admission | All blocking findings resolved, cumulative CI green, deployment smoke test | Not admitted |

Do not infer that a finding is closed solely from the cumulative workflow result.
Do not merge or deploy until the blocking dispositions are verified.

## E1 evidence mapping

The 16 mapped findings above have targeted numerical evidence, not blanket visual closure. The other 51 findings retain their existing review status. The original screenshot QA explicitly does not independently recalculate numerical algorithms; preserve this distinction. No finding is marked fully closed without matching its original requested behavior.
