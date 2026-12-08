# R2.45A — Exact long-term chart qualification

Baseline c4e1cb05f5827831cb5e6e71f465352975cb4e3a. User reported approximately 40 s heatmap, 14 s duration/histogram, 21 s monthly box for 1980-01-01 through 2026-12-08.

- Daily chronological labels formatted once per unique local civil date. Exact temporal grouping, missing cells, native timestamps and timezone correction preserved.
- Exact heatmap matrices and ascending duration ranks reused within the existing session-owned bounded scientific cache. Content digest covers every selected numeric observation and timestamp, not just endpoints; includes relevant hour coordinates and time basis.
- Large temperature histograms use exact server-side equal-width bins; bin edges deliberately become explicit instead of browser-selected nice bins. No claim of identical previous automatic bin boundaries. Count or physical interval-hour weighting conserved.
- Large temperature monthly boxplots use Plotly's linear quartiles (Langford 10, rank n*p-.5) and 1.5 IQR fences including Plotly rounding tolerance. Preserve all outlier values. Source: https://github.com/plotly/plotly.js/blob/main/src/lib/stats.js and src/traces/box/calc.js, src/lib/search.js. Chart CSV explicitly exports actual bins or box summary, with original filtered data CSV unchanged.
- Compact route only for qualified temperature floats, >=100000 rows. Smaller data and other variables, violin charts, unsupported cases remain on the existing route. Duration curve retains every rank (no downsampling). Avoid preparing native ground frame when no ground columns exist.
- 1/10/47/100-year synthetic hourly benchmark uses 1536 MiB cgroup. Separately times preparation, filter, figure build (includes grouping), narrative, serialization, payload size, local HTTP transfer, JSON parse and browser rendering. Raw comparator disables compact paths/cache, not historical release; warm repeats are cache eligible, no fixed wall-time guarantee. Browser timing is local harness not public Streamlit round trip. Scientific correctness, memory and reduced payload are gated; user-facing latency requires real runtime measurement.

Browser benchmark also compares all rendered monthly quartiles and fences against the actual raw Plotly calculation on the same runner, using the installed Plotly.js version. This is a gate, not a claim of passing results before execution.
