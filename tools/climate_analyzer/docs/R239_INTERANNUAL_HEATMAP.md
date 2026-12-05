# R2.39 — Universal interannual heatmap recovery

Independent branch from qualified R2.37 FINAL HF2. R2.38 currently has
unresolved integration failures; consolidate only after qualification.

The shared explorer exposes Year directly, independent of global time basis.
For measured reference data the original qualified day-hour matrix remains
unchanged; week/month hour views use only its occupied qualified cells.
Year maps use existing calendar grouping of original native source labels.
Daily supports day/week/month, monthly supports month, annual retains its
native profile. No artificial hours or interpolation. 10-min and approximate
hour labels can use descriptive interannual statistics, without relaxing the
hour-of-day qualification. Scalar quantities only in reference policy.
Native daily/monthly cell identity is retained; descriptive reduction uses
available observations, totals only for explicitly extensive source statistics
and labelled as observed sums, not complete-period totals. Missing years and
cells remain NaN. Canonical plotting, axis, palette, presentation and export
kernels retained. Generic, shading and natural ventilation Year selectors
no longer depend on Calendar profile.

New deterministic tests plus DWD live browser month-by-year interaction and
the existing 13 qualification jobs. No merge or hosted release on submission.
