# R2.37 FINAL HF2 — Sidebar transition and table audit

HF1 run 47514375999: 10/13 jobs PASS. Both theme matrices pass all 144
geometry cases (synthetic representative rows, real renderer). All three
live provider jobs reach setLocale after the 390 px selection probe, then
wait 30 s for an absent sidebar expand control. Both full regressions pass.

Streamlit 1.63.0 Sidebar.tsx explicitly collapses when shrinking to mobile;
styled-components.ts animates the width/transform for 300 ms. The previous
test used a single bounding box as evidence of collapsed state even if
React had already changed aria-expanded. HF2 waits for coherent native
state and uses the actual expand/collapse buttons. No product CSS/sidebar
state override, no reload, no local-storage reset, no forced click.

Live provider probe also exercises mobile locale changes and validates
selected variables, restores desktop viewport and native sidebar access,
records transition evidence, then continues the original full provider
qualification. A product-side native sidebar defect is not yet excluded
until browser evidence passes. HF1 table layout and scientific code unchanged.

Global inventory: 198 calls; 17 candidates. 13 inspected source locations
classified as independent labelled controls/metrics/bulk actions or the
two HF1 table tracks. Remaining candidates are printed with full local
source context and marked REVIEW_REQUIRED; closure requires review.
Native tables/editors are not equivalent to independent column grids.
No application-wide grid override.

Admission requires all 13 CI jobs PASS plus remaining audit review.
Actual hosted Android verification remains separate. No merge on submission.
