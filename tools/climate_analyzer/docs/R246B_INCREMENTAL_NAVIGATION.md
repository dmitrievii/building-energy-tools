# R2.46B — Incremental navigation lifecycle, first safe isolation

Cumulative from qualified R2.46A HF2 6f1040c4e334d630d1d2940b650c04a24837c84e, 27/27 jobs PASS. Main remains R2.45C HF1 until merge.

## Evidence and scope
R2.46A: every measured page navigation and local group expansion executed app.main; group expansion ~0.61–0.85 s desktop, Temperature median ~0.59 s, Overview ~0.96 s. Client-side Overview tabs 83–116 ms and zero reruns/WS traffic. Ordinary page navigation's measured server portion is often small. Do not equate remaining time with pure browser rendering.

## Production change
- Preserve existing native buttons, IDs, Material icons, grouping, locale, selection and session-local expansion state. Source admission and page ownership remain in full app run.
- Render only the navigation tree within a Streamlit fragment in its own sidebar container. Open/close and reselect current page do not call scientific analysis, filter, provider or report code. A genuine admitted page change or service exit invokes exactly the canonical app rerun, not a second solver.
- Do not capture climate arrays, figures or app module state in the fragment. Read live admitted pages from session state. No migration of chart widgets, provider selector or global mutable parity wrappers to fragments.
- Default candidate enabled; environment IGE_R246B_NAVIGATION_FRAGMENT=0 restores original full-run native navigation. Fallback for non-Streamlit test doubles lacking fragment.
- Browser census qualification receipt counts app.main entries (including interrupted runs) separately from navigation-tree renders. Only rendered when IGE_R246A_CENSUS=1.

## Qualification
Four matched workload jobs, 390/1280 width × legacy/incremental. Five repetitions each opening/closing Climate, Explore, Design, active-group collapse/reopen, selected-page reselect, all sixteen EPW analysis pages, source activation, existing desktop exports/language switching. Exact app-entry and scientific receipt identity invariants for every incremental group and same-page click. Legacy requires app entry and fresh full receipt. Report median/P95/max by group and direction. 150 ms aspirational group target, no waiver of exact functional assertions if slower. Full original regression, measured provider flows, mixed comparison, cloud-bounded session/memory and long-term chart qualification retained. No actual user-device or public cloud latency claim.
 
## Explicit limits
This stage removes local full reruns, not all page navigation. Actual route changes still execute full app because source admission, mutable compatibility wrappers, global filter widgets and report capture remain coupled. Client-only group control (zero network) would require a separate native component architecture; this fragment still communicates with server. No premature persistent-module/shared-frame migration. Do not claim improved physical computation or general page latency until measured. UTCI, EPW activation, Overview eager tab statistics and browser asset/transport overhead are next evidence-driven targets.

## HF1: three-way routing experiment (legacy / fragment / native client)
R2.46B original run 48177851263: 29/29 functional PASS. Group median desktop 872→575 ms, mobile 986→590 ms, 95.25% less WS payload; 70 group toggles and 2 reselects caused zero full runs. But 150 ms target missed, and desktop Temperature 604→821 ms, Overview 856→1108 ms; potential fragment escalation overhead must be isolated.

HF1 introduces native keyed Streamlit expander with on_change="ignore" for browser-owned local open/close state (Streamlit 1.63.0 supported public API). All available page buttons rendered with direct callbacks, outside group fragments. Current-page no-op is a separate single-row fragment only; service exit remains actionable. Group expansion hints on server are NOT the browser's live state. Browser persistence across ordinary reruns and language changes is an admission test; reconnect restoration is not claimed. Existing legacy mode (0) restored as safe default until HF1 evidence justifies promotion; mode 1 retains original fragment experiment and mode 2 is new client candidate. All candidate provider/comparison/EPW browsers and bounded cloud use explicit mode 2. Full numerical regression default legacy plus specific AppTest candidate coverage.

Six matched navigation jobs (390/1280 × 0/1/2). Strict client group invariant: actual details.open changes, unchanged nav revision and app/source receipt, zero sent and received WS bytes. Page transition: exactly one app.main; escalation delta 1 only in mode 1, zero for modes 0 and 2. Fragment body duration and counters are separately recorded, including active-row no-op. No scientific frame retained by navigation. Native group labels, icons and page keys kept; adapt qualification selector to distinguish summary from destination rows. Preserve legacy rollback.

Performance targets: client toggles median ≤150 ms, page transition latency no worse than legacy within measured variability. No fixed latency gate added before controlled evidence; 31 integrated jobs. Promotion to default and deployment require comparative evidence and confirmation of actual public-runtime activation. Historical external scripts that explicitly expect group buttons may require adaptation before promotion. No claims of performance closure yet.

## HF2: namespace recovery and explicit performance admission
HF1 run 48184945934 completed 25/31 PASS. All six navigation jobs stopped at the source-selection call (line 2436): local `const mode` shadowed the existing asynchronous `mode()` helper. Rename only the experiment namespace (`navigationMode`); retain original evidence field `mode`. The harness contract executes the actual census entry path with a sentinel source helper in each mode, preventing a recurrence that syntax-only checking misses.

Client group state is checked for all three groups after every genuine page transition and after each desktop canonical export; locale transitions are checked independently at both viewports for the client candidate. These persistence checks run outside measured navigation windows. Keep existing zero WS, scientific identity and exact route/escalation invariants.

An additional admission job consumes six independent coverage/operation artifacts, requires all sixteen EPW pages and complete group repetition evidence, reports pooled and per-direction median/P95/max and matched legacy differences, and rejects client toggles with nonzero WS bytes or full runs. Fixed targets from HF1: pooled client group median <=150 ms at each viewport; desktop Temperature <=604 ms and Overview <=856 ms. Mobile route deltas are reported, not assigned an unapproved numerical threshold. These targets are now strict evidence gates; no change to legacy production default, no promotion or deployment on pending/failed evidence. Total 32 jobs. Reconnect persistence and public-cloud latency remain outside this campaign.
