# R2.37 FINAL HF1 — Responsive Measured Variable Table

User screenshots show Streamlit stacking the six columns in mobile mode.
Preserve the desktop table semantics, not global desktop zoom.
- Scoped inner table viewport, six proportional tracks, 880 CSS px minimum
  width, local horizontal scrolling; native controls, search, pagination,
  localization, and QC state unchanged. Minimum width is an engineering choice.
- Shared renderer used by all three providers. No science/provider changes.
- Browser fixture uses production renderer with synthetic representative
  provider rows: 360/390/430/768/1024/1440 CSS px, EN/DE/ES/RU, both themes,
  all providers. Geometry, overflow, selections, QC, search and pagination.
- Existing live provider browser adds 390 px real table selection round trip.
- Static inventory of all Climate Analyzer Python column and native table
  calls, wide/dynamic column candidates flagged for review. Not a complete
  visual audit of every page. Native dataframes/editors are distinct.
- Admission requires CI evidence. Actual Android hosted verification separate.
