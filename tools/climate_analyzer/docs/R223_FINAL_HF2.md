# R2.23 FINAL HF2 — Responsive Language Selector & Sidebar Cleanup

Live mobile evidence (2026-12-01) showed an off-screen/clipped language popover
and an obsolete non-English-only localization progress notice.

- Remove sidebar rendering of app.partial_notice uniformly. Keep the catalogue
  key and release residual review ledger; this is not a claim of full translation.
- Override the actual native Streamlit column minimum widths locally with a
  shrinkable title track and reserved popover track. The title may wrap; on a very
  narrow sidebar the button moves to its own right-aligned row rather than clipping.
- Preserve the native popover, all four flag/code labels, choice names, callbacks,
  canonical selection state, and the original source/analysis/report algorithms.
- Re-pin the audited UI adapter blob after verifying that its translation functions
  remain unchanged. No translation catalogue changes.
- Dedicated branch CI runs exact shell/adapter regressions and 40 responsive
  locale/viewport/theme cases (320/360/390/768/1440 px, light/dark). Evidence is
  collected against the actual application shell. Native phone hardware is separate.
- Keep climate-r223-final and main unchanged until the scoped browser gate passes.
  No automatic promotion of the publication status.
