# R2.46A — End-to-end performance census (initial campaign)

Baseline: main 399ffd5ee3e8cf032d48aa724105a9929977a2a3 (R2.45C HF1). No production algorithm or preference changes intended. Enable only on controlled runners with IGE_R246A_CENSUS=1.

## Evidence contract
- Full run receipts: session-local sequence, correlation UUID, page/source kind/row count, nested span intervals, cache hit/miss/build counts, repeated scientific-key build counts within a run (keys not emitted), observed memory before/after, chart count, bounded truncation counters.
- Critical path: union of measured spans, not sum of nested durations; server residual separate. HTTP Session.send spans include synchronous requests and redirects; streamed body reads, background workers and non-requests clients are not separately attributed. Cache builds and copies are nested. Memory observations are not peak allocation measurements.
- Browser: actual native controls; CDP HTTP encoded bytes and WebSocket payload bytes (not TCP/TLS overhead). Existing helpers include retries and quiet guard delay; do not compare those numbers to pure click-to-render without identifying boundary. Composite helper spans can overlap; do not add them. Matching run receipt, chart UUID and two animation frames for EPW navigation. Browser/server clock domains independent; remaining wall time not proven pure rendering. DOM receipt sampling can miss transient/interrupted runs; fragment runs are not full-run receipts.
- Statistics: median/min/max by operation, boundary, detail, viewport; empirical P95 only with at least five samples (small samples descriptive, not production SLO evidence). Capture failures and partial artifacts.
- No source IDs, query text or raw cache keys recorded in new census receipts. Existing qualification artifacts retain their established fixture evidence.

## Coverage and exclusions
| Domain | This campaign |
|---|---|
| EPW | Real local file upload/activation; all 16 non-source pages repeated desktop/mobile; source entry; desktop canonical CSV exports and locale |
| Measured | Existing real AT/DE/CH selection, QC, annual download, native/physical explorer, chart selectors and live resolution matrix |
| Catalogue | Existing Find/Measured search isolation, commit and startup helpers |
| Comparison | Existing measured/mixed comparison qualification, helper timings (not every basket operation separately) |
| Long-term | 1/10/47/100-year synthetic full app and isolated chart benchmarks |
| Memory | Inherited long-term memory and cloud bounded jobs; snapshot observations |
| Not yet exhaustively timed | Every subview, filter permutation, advanced solver parameter, map pan/zoom, report generation, PDF/SVG/HTML, multi-user load, public production network/activation, true browser main-thread/render and streamed HTTP subphase attribution |
| Startup | Fresh runner and first entry observations; no universal cold/warm/reconnect distribution yet |

The scope is an initial measurable census, not proof of exhaustive latency coverage. Follow-on priorities are driven by observed data. Preserve existing scientific and memory regression gates.

## HF1 browser admission recovery
Original candidate 9f15e79: 5 browser failures. AUT, DEU and cloud-bounded browser failed before their intended measurements with ReferenceError: Cannot access 'census' before initialization (existing local catalogue receipt shadows imported namespace). Both new navigation jobs failed at module entry with ENOENT on artifacts/r229/catalog-file-fixture.json, which their local EPW upload route does not use. Both targeted Python gates passed at review time; complete regression still running. All eight chart benchmarks and four long-term memory jobs passed.
- Rename only the new probe namespace to performanceCensus. Keep the existing catalogue receipt variables and original browser assertions.
- Make the legacy fixture dependency explicit by route, including the new local EPW navigation census. Retain strict file loading for the live EPW and original geographical routes.
- Add a dedicated Node qualification job for route/namespace contracts and descriptive percentile behavior. Preserve all 26 original integrated jobs, plus this new one.
- Always publish partial navigation coverage and failure details even if later interactions fail.
No scientific production calculation or new optimization in HF1. Full coverage and actual waiting-time findings remain pending successful measurement.

## HF2 — active-view readiness
HF1 finished 25/27 PASS; both full Python suites 2618 passed, 11 skipped, 1148 subtests, 364 targeted passed. Only the two navigation sweeps timed out after EPW activation. Inspected desktop artifact 16211591819: completed Overview receipt source_kind=epw, charts=2, server_seconds=2.9016023; screenshot shows active Dataset tab with 8760 records and tables, charts in inactive Monthly summary and Seasonal summary tabs (confirmed in app.py). Previous predicate incorrectly required visible charts whenever any charts were published. The 180 s timeout is not application latency.
- Match fresh run, canonical page and expected EPW source, then independently gate selected tab, visible chart containers, rendered current-run graph, inactive-tab/expander scope, activity and exceptions. No assumption that hidden charts are rendered.
- Record all gate outcomes, visible/hidden chart counts and milestone timings in logs and operation receipts; fail immediately on a visible exception, preserve timeout diagnostics. Require two animation frames and recheck same run before declaring readiness.
- Separately measure client tab switch to Monthly summary (requires actual current-run chart) and Dataset (legitimate table view), with exact unchanged run identity. Add three Node tests for hidden charts, stale/unfinished charts, incorrect source/page/tab and activity. All 27 integrated jobs retained.
- Readiness polling adds up to approximately 50 ms observation granularity; milestone times measured from entry to the readiness function, not from click. Public runtime and exhaustive coverage remain pending. The desktop server log also reports automatic Arrow mixed-type conversion of a presentation table; record as a later performance audit finding, no unrelated production change here.
