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
