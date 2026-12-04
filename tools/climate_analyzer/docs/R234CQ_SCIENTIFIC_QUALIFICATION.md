# R2.34C-Q — scientific qualification and admission record

Status: PARTIAL QUALIFICATION. Not admitted to production.

## Source documentation reviewed 2026-12-03

- Daily: https://data.hub.geosphere.at/de/dataset/klima-v2-1d
- Monthly: https://data.hub.geosphere.at/dataset/klima-v2-1m
- Annual: https://data.hub.geosphere.at/de/dataset/klima-v2-1y

Daily products contain both scheduled observations and derived statistics. The
observation schedules changed in 1971 and 2003. The annual product derives
climatological statistics from hourly/daily/monthly records; complete
underlying data are required by the provider. The provider explicitly warns
about series discontinuities associated with sensor and station changes and
recommends homogenized HISTALP for robust long-term climatological analyses.

A matching field name and unit across collections is NOT a statistical mapping.
Every candidate needs an authoritative parameter definition, matching physical
windows, reference conventions, completeness/quality rules, and (for means)
the original statistical weights. Station coordinates alone do not prove
historical station identity or homogeneity.

## Implemented qualification components

1. calendar_aggregation.py: complete calendar-month/year aggregation for
   explicit SUM, MIN, MAX and WEIGHTED_MEAN rules. Missing/nonfinite periods
   return no qualified aggregate; zero remains valid. Weighted means need
   explicit positive weights. No implicit duration conversion, hourly
   reconstruction, gap filling, direction averaging or threshold counting.
   This is a research/test operator, not yet wired to actual GeoSphere fields.
2. calendar_parameter_census.py and calendar_census_cli.py: preserve exact
   native metadata records, units, matching flags, code-list references,
   SHA-256 fingerprints, raw response bytes and retrieval receipts for daily,
   monthly and annual resources. Same-ID/unit correspondences are review
   candidates only. Zero actual field mappings are admitted.
3. scripts/r229_browser.mjs: opt-in real-app candidate mode uses the existing
   measured browser, native selection, map highlighting, draft isolation,
   country/dataset filtering and four-locale checks. It does not replace the
   existing R2.29 default campaign. The new browser mode checks request
   surfaces; it does not yet execute a native data load from the UI.
4. Existing R2.34C workflow extended with conservation/census tests, live
   native archive checks, live metadata census and a separate browser job.
   Workflow execution remains unconfirmed.

## Executed local evidence

Python 3.13.5: 9/9 unittest cases PASS. The four local source/test files
match repository Git blob hashes:

- calendar_aggregation.py: 38fd7cc48265d9f3015727bf5430d8f2b93757af
- test_r234cq_calendar_aggregation.py: 225c2449408f8e766d75b624e9ea39f6d693687d
- calendar_parameter_census.py: 9328d1ec9d87f5233a9601d156880414c1dee27a
- test_r234cq_parameter_census.py: ab532829d001969e88d9a99ecec9dc5d157e8fe9

Conservation: synthetic 366 daily values 1..366 produce 67161 both directly
and via 12 monthly totals. All four operators agree at relative tolerance
1e-14 in the multistage fixture. Century leap-year cases, explicit weights,
missing values, duplicate labels, out-of-range labels, and unreviewed parameter
mapping refusals were tested. These are mathematical and census-schema fixtures,
not comparisons of real GeoSphere observations.

## Remaining qualification

Local DNS prevents repository cloning and official metadata access.
Live parameter census and source response qualification are not complete.
The branch workflow and browser tests have not executed as of this record.
No actual cross-resolution parameter conservation claim or production admission.
After collecting official metadata, review the candidate correspondences,
qualify identical station/parameter/statistic/interval pairs with real native
daily/monthly/annual data, verify original quality and completeness policies,
and complete full legacy regression plus actual UI load/export checks.

Do not change PR #169, PR #170, or the R2.34B-Q parent branch in this stage.
No merge/deployment. R2.33B failed workflows require separate reconciliation.


## HF1 consolidation (2026-12-03)

The canonical continuation is climate-analyzer-r234c-calendar-native. The
parallel qualification branch 65b0ac9 is preserved as an evidence reference,
not deleted or merged into main. Imported its calendar conservation and semantics
modules, strict nonnumeric-source-token rejection and associated tests. Its
census diagnostic is integrated into the single native-calendar workflow. The
shared r229 browser mode carries forward resource transitions, native forms,
map/filter/locale assertions and the HF3 measured-filter React Aria helper;
the duplicate standalone browser workflow is not copied.

B-Q HF1 adapter, runtime bridge and tests imported byte-for-byte from b0cb558.
B-Q HF1 qualification run 47131064238 confirmed 39/39 fixture cases under 3.14
and successful 3.12 job; all three live temperature tests failed for empty
numeric coverage of the selected stations. This is separate from the corrected
parameter-order defect. Those live tests and full regression still require
separate recovery. No claim of B-Q live parity is made.

Corrected native calendar fixture request construction using named arguments,
preserving the immutable request contract. Live Daily/Annual test now checks
station 105 and native rr field, which the prior live census actually fetched.
Prior browser screenshot in artifact 15719294037 confirms visible GeoSphere
dataset selector, but old generated DOM-key locators timed out. New browser
uses the unique labelled selectbox and real native interactions, retaining map
and source identity requirements. Browser recovery remains unverified.

Live census artifact 15720709839, run 47103351798, Wien Hohe Warte station 105,
2024: daily 366 records, monthly 12, annual 1. Official metadata contains
130/420/212 fields (including flags), 1116/1145/1141 station entries respectively.
Independent inspection of retained CSV found 167 daily rr=-1 records.
The official daily parameter description explicitly identifies -1 as no
precipitation, and 0 as less than 0.1 mm. Raw sum 662.4 mm; diagnostic sum
after decoding only that documented dry-day code 829.4 mm; monthly total and
annual native value 829 mm. Residual 0.4 mm is compatible with rounding but
does not establish equivalence of physical windows or quality policies.
Only the research reduction decodes the code, conditional on live metadata
confirmation; native CSV, source values and quality flags remain unchanged.
Unknown negative codes refuse aggregation. No automatic scientific mapping
is admitted. New regression verifies raw preservation and code rejection.

No changes to DWD branch, PR #169, main, or B-Q HF1 branch. New qualification
requires actual CI execution; no new PASS status asserted before evidence.
