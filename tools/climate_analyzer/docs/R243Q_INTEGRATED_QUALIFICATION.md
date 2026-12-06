# R2.43Q — Integrated production qualification

Base: qualified production commit 6a9612e6e6eb906e0db52e7ce6ee21709031ef1d.
This stage is not a new physics implementation. Qualification uses the
existing R2.43A/B/HF1B/HF2B/HF3B contracts plus one observed source cadence
normalization correction.

## Scope and gates

1. Re-run the localization census for all 901 registered source identities
   and four languages, using the checksum-verified metadata seed.
2. Run focused R2.43 contracts and the entire regression suite on Python 3.12
   and 3.14. Add real Streamlit AppTest controls for all five reference cadences
   with locale switching, and physical EPW-like hourly control parity.
3. Re-run actual EPW, three-provider measured, comparison and cloud-bounded
   browser scenarios; explicitly enable the overlay check in the bounded
   runtime. Keep existing chart/CSV/source equality gates.
4. Three independent live matrix jobs, one per provider. Each job requires
   two representative observed variables at each of five cadences, with
   original reference label and value conservation, scientific chart
   admission, four-language overlay and meteogram rendering and real
   filtered CSV serialization. Record failed acquisitions separately from
   scientific or visual assertion failures. Require all 15 cells to pass.
5. Confirm post-merge CI and actual deployed revision independently of
   repository qualification before claiming production runtime admission.

## Swiss cadence correction

MeteoSwiss stores t/h/d/m/y in canonical_native_resolution, whereas the
shared global filter expects 10min/hourly/daily/monthly/annual. Normalize
the declared cadence and cross-check it against the loaded fields before
rendering any controls. In particular daily/monthly/annual must not expose
hour controls, and annual must not expose a month selector. No physical
calculation or interpolation is changed.

## Evidence and limits

Live matrix: real representative observations, not exhaustive live
downloads of 901 parameters. The full registry census and prior product
tests separately cover broad parameter identity. Matrix rendering uses
actual shared Python figure/presentation/export functions; AppTest covers
the native UI for all five cadences in four locales, and inherited
Playwright covers the real provider and EPW browser routes. It is not a
claim that every possible parameter, chart, resolution and locale was
clicked in a browser. Production server revision is independent of CI.
Native reference observations remain chronological; no unqualified
aggregation or hour reconstruction is introduced.

## HF1 — production smoke reconciliation

The active PR83 provider-backed smoke now drives the shared measured country/dataset filters, exact provider station, native 10-minute resolution, date controls and searchable checkbox table. It retains the live rr/rrm/sh probe and all five physical analysis scenarios, requires actual native CSV and nonempty numeric Plotly charts, rejects the obsolete liquid explorer alias and uses canonical navigation. On the R2.43Q branch the smoke runs against the exact local checkout; main/scheduled runs still target Streamlit Cloud. Candidate admission is separate from verifying the deployed revision. The prior compatibility script remains untouched; the active workflow has no legacy navigation fallback.

## HF2 — native widget synchronization

The active smoke no longer waits for the absent plural caption `Measured variables`. Frame selection requires the exact visible native widget key, checks app errors and waits for rerun quiescence. Date widgets accept both native segmented and text controls, using their scoped field keys. The analysis popup uses the actual canonical control and verifies its committed selected value; text explaining scientific semantics remains a separate required assertion after figure rendering. Local diagnostic receipts are mandatory; public-host receipts remain optional because they are diagnostic-only. Failure receipts include the visible widget inventory and page snapshot. No scientific calculation, required source parameter, or physical analysis scenario is removed.

## HF3 — native CSV export and Arrow-safe metadata

HF2 reached the real fixed-cadence Data Quality page with 1008 observed records but no native CSV control. Add a common native download to fixed-cadence and native calendar routes, serializing the exact loaded source dataframe with its original index and selected QC fields, not hourly or filtered analysis data. Mixed key/value station and temporal metadata are rendered as display-only strings; scientific numeric tables remain unchanged. The new scalar widget initialization no longer writes a brand-new view key and explicit default simultaneously; existing canonical reset synchronization is retained. The browser verifies the actual native CSV widget, native timestamps, cadence and independently probed valid record counts. Local runtime tracebacks still fail the smoke.

## HF4 — exact reviewed localization adapter reconciliation

HF3 production smoke passed, including 1008 records for each of rr/rrm/sh and all five physical analysis scenarios. Both full Python regressions had one identical failure in F-Q14 reviewed adapter admission. Compared the prior approved runtime blob c82f049b7b4f05f427fd090810aeff2cd347b132 against HF3 blob 3c5a021a154786ad2813b3108de9b2248eb8d0cc: the complete prior file is an exact prefix, with only the display-only historical_metadata_table helper appended. No existing translation map, message adapter, import or scientific function changed. Update the exact reviewed blob SHA only; preserve the fail-closed hash gate. Add a four-locale runtime message parity and unreviewed-blob rejection test. Re-run the complete qualification and production smoke before merge.
