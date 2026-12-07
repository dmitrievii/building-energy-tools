# R2.44A — Emergency measured memory stabilization

Baseline: production ac9f7284e3904cf916d43c02d5c2fa2be2b5a535.

## Design

- One process-wide reentrant measured-operation lease, using actual raw cgroup memory usage and a reserve. Refuse concurrent measured heavy operations, rather than holding multiple independent working allocations. When no finite cgroup is visible, use a conservative 384 MiB per-operation fallback.
- Request row estimate from inclusive calendar bounds and native cadence, with per-provider temporary allocation allowances. No silent temporal truncation, variable removal, interpolation or modification of physical calculations.
- Protect existing active source, saved reports, comparison entries and prepared downloads. Only recomputable caches belonging to the current session may be reclaimed by admission.
- Checkpoints before source batch/archive decode and merge, canonical activation, measured analysis, overlay table construction and chart serialization. Discretionary cache retention is refused under pressure, in addition to existing per-pool retention ceilings.
- Large native CSV serialization is deferred until explicit Prepare download; small existing export UI and file names are preserved. Source selection can be reached without rebuilding previously loaded measured fields.
- Admission estimates are conservative heuristics, not measured high-water bounds or a claim of OOM immunity. A single unexpected provider response, non-measured workloads, other workers, external host limits, and native allocation peaks can still cause pressure. Existing EPW and report resource ownership are unchanged.
- R2.44A does not implement a global allocator or disk-backed arrays, lazy per-chart scientific computation, WebGL, comparison unification, or download progress. Those belong to the subsequent R2.44 stages.

## Qualification

Retain the full R2.43Q regression, four-locale registry, three-provider live matrix, real browser cases, bounded 1536 MiB cloud browser, and exact candidate GeoSphere precipitation/snow smoke. Add 1/10/37/100-year synthetic five-field cases under an actual Docker cgroup with no swap, repeated native-overlay selection and full source/CSV record identity. Record real container peak and operation time; refuse impossible allocations before attempting them, preserve prior user state. Require 1/10-year and 37-year single-series operations to pass; a larger workload may be explicitly refused, not silently reduced. 100-year refusal is not 100-year support. These synthetic tests do not establish the public Streamlit host limit or representative live long-term archive behavior. Final deployment remains gated.
