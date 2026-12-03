# R2.33C-Q0 HF1 — Documented source schema reconciliation

Status: partial; no live CSV evidence; not production admitted.
Based on Q0 6ec97cbe45e6de0924720a015865e48821057558; frozen C2A/B/C PRs unchanged.

## Evidence obtained
Official download documentation:
https://opendatadocs.meteoswiss.ch/general/download
Official demo linked by that page:
https://github.com/MeteoSwiss/opendata/blob/main/notebooks/MonthlyMeanGlobalRadiation_HAI.ipynb
The demo explicitly documents single quotes in headers and REFERENCE_TS versus
reference_timestamp; links a single HAI native monthly file. The actual
current CSV bytes could not be retrieved (local DNS; web fetch inaccessible).
No user-supplied collector evidence or CI artifacts yet.

Daily UTC precipitation rka150d0 differs from rre150d0 (06 UTC daily window).
The official forecast documentation describes rka150d0 as UTC calendar-day
precipitation, available for station verification; independent observation
implementation documents its presence in SMN and automatic precipitation.
https://opendatadocs.meteoswiss.ch/e-forecast-data/e4-local-forecast-data
https://climateexplorer.app/explorers/meteoswiss/
https://github.com/chriguschneider/hass-meteoswiss-weather/blob/master/docs/ogd.md
These are evidence for a candidate, not the current official observation
dictionary. Admit only if actual observation dictionary confirms unit,
resolution, statistic and explicit UTC boundary semantics. Distinct quantity
key calendar_day_precipitation_mm; no merging with 06 UTC total, no automatic
production canonical routing. Candidate registry increases by one code.

Official quality and snow guidance:
https://opendatadocs.meteoswiss.ch/general/faq
Five-day review is normally applicable, with delayed precipitation review;
automatic snow not official. Neither lifecycle nor age certifies a value.
Actual flag columns/codes remain unqualified.

## Changes
- Normalize documented header variants; reject duplicate or empty normalized
  headers, preserve original names in attrs and audit output, strict row widths.
- Preserve explicit now opt-in through STAC pagination fallback.
- Recognize single native monthly archive as alternative catalogue-level
  lifecycle, not proof of per-station or per-year coverage.
- Record original header spellings in extended network metadata.
- Separate UTC calendar-day and shifted precipitation; extend candidate audit
  quality caveats for rka; reject wrong aggregation offset.

## Numerical evidence
Local Python/pandas isolated synthetic probes: 16/16 PASS, three extracted
functions matched 32-bit FNV-1a fingerprints against connector-fetched source:
read_csv c7894ccf; normalize_csv_headers 88507382; timing_matches 41c5b618.
Cases: legacy and modern headers, original headers, leading-zero flags,
missing value, cp1252 and zero, duplicate timestamp aliases, duplicate
normalized codes, empty normalized header, duplicate raw header, extra/missing
row field, explicit UTC calendar boundaries, refusal of absent boundary,
shifted day and local-time descriptions. This is not a full repository run.
Five new repository test methods cover legacy parser, collisions, flag
preservation, now pagination and two daily precipitation variants; pending CI.
No complete registry or archive naming closure is claimed. Actual all-network
CSV, official inventory dates/flags, unknown official codes, observed filenames,
per-station archive coverage and full repository qualification remain blockers.

All 39 workflows on frozen heads nonterminal, zero artifacts on the three
dedicated runs when inspected. No new PR, shared production changes, merge
or deployment. Await real source evidence before C3.
