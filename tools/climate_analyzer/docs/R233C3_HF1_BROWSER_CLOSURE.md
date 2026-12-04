# R2.33C3 HF1 — exact station selection and native export qualification

Parent 99d1b18; four numerical jobs PASS. Browser run 47148497702 / job 144403272454 failed at a non-unique text locator: BER correctly yielded one exact Bern / Zollikofen and seven legitimate partial-name results. All six network catalogue receipts and country CHE / SwissMetNet filters had passed. Evidence artifact 15748577144.

This is a browser-test correction, not a change to the station search, source provider, scientific registry, or production algorithms. Use the actual DOM attributes data-kind=station, data-provider-id=BER and data-exact=true, and the SwissMetNet network label. Require the exact committed canonical network/station receipt after clicking. Retain the full result evidence (including partial matches).

Every native resolution t/h/d/m/y must show its canonical committed receipt and matching variable controls, with station identity and map highlight unchanged. The existing proven native multiselect interaction is reused for annual temperature tre200y0. Four locale transitions must retain both station and resolution, selected field and highlight. Live CSV export must have the exact two-column header, unique UTC Jan 1 annual reference labels, multiple years and at least one finite numeric value. Preserve archive semantics and native-only analysis route. Save actual counts, years, and min/max to browser evidence. This verifies five selector routes and one live annual export, not live loading of every resolution/network or generic building-physics page admission.

No production code changes. No merge or deployment. Full regression on parent was still running when inspected; target C3 qualification and any automatically triggered regression must complete before admission.
