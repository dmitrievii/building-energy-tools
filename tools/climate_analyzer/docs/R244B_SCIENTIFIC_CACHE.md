# R2.44B — Persistent scientific cache and lazy computation

Baseline: qualified R2.44A, main 0b20c5bc6988af7a24b53cee79ba1d3d97dd15c4.
Measured cache is session-owned, bounded to 96 MiB / 8 entries, checked against
R2.44A live headroom. It persists across reruns, not process restarts. No disk
persistence, no global private-data cache and no full-frame hashing or pickle.
Active source object identity and weak reference guard the cache; activation
invalidates private pools. Prepared hourly science keys include pressure,
psychrometrics, solar and clock settings. Cached results are copied before
mutable consumers. Provider fields and full reference projections reuse exact
source normalization. Heatmap admission is deferred until the heatmap controls
are selected; exact selected timestamps and source identity key the matrix.
Overlay coordinate filter uses only required calendar columns. Large fixed
cadence native trace coordinates are vectorized; no decimation, WebGL,
interpolation, statistical changes or fabricated labels. NaN gaps serialize as
null, and calendar/sub-microsecond reference labels retain the original path.
Vectorized cadence inference preserves the previous nearest-even rounding.

Qualification: retain all R2.44A gates; four synthetic cgroup runs use the same
five-field 1/10/37/100-year workload, full source table equality and repeated
single/two/single series construction. Record preparation, overlay, export
table, serialization, cache hits/builds, total wall time and cgroup peak.
Require all 1/10/37-year views to pass and repeated science preparation to hit
cache; 100-year safe refusal still possible. Compare to R2.44A archived results
with runner-variability caveat. This is not a live multi-decade browser or
public-host qualification. No claim of a speedup until evidence is collected.
Native CSV on-demand and chart safety checks remain. R2.44C–F address remaining
UI, comparison, and chart/export presentation bottlenecks.
