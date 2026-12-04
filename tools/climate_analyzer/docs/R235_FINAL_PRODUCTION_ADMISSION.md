# R2.35 FINAL — production admission

Date: 2026-12-04. Qualified baseline 839fbe5c639a1ca5882d9de7015f98b26d0a91f6. Original main a36f7fc8f5fb9d4b7679313ef60830fe58dd4d01 is the verified ancestor; no divergence. R2.35 FINAL changes only release activation, admission metadata, and explicit default/rollback contract tests. Normal Streamlit entrypoint defaults to the same three enabled flags used in HF2. Import-only unit tests and isolated explicit flag configurations keep their existing behavior. The previously qualified scientific and UI paths are unchanged. Retain the technical beta deployment and the existing publication prohibition; no declaration of public clearance.

## Evidence
- R2.35-Q run 47203614066: six qualified directions, 1974 regression tests and 1118 subtests on each interpreter, 15/15 representative temperature cases, all 173 observations per provider valid.
- R2.35-Q HF2 run 47309578311: both residual gates PASS, 6 focused tests per interpreter, real EPW source ZIP and active EPW identity, live AT/DE/CH comparison with 28 common annual labels and four languages, separate-session basket isolation and shared metadata snapshot, 587.8 MiB peak in a 1536 MiB test container, zero OOM events.
- Reuse evidence for unchanged algorithms and runtime flags. Final launch-default change is independently tested; prior regression numbers are not a fresh run on final commit.
- Native calendar statistics are not hourly simulations; unqualified building design/comfort/solar geometry, cross-resolution aggregation, and mixed measured/EPW comparisons remain restricted. Three slots, 48 MiB comparison and 96 MiB catalogue retention budgets remain.

## Deployment
Existing beta host follows main; actual hosted build and app identity must be verified separately. Retain publication status BETA_CANDIDATE_NOT_YET_PUBLICATION_CLEARED. If needed, reboot existing app rather than change its URL or interpreter. Rollback: fresh process with IGE_R235_RELEASE_PROFILE=0 and all individual R2.35 flags unset, or revert this release through normal repository history. Do not equate public HTTP health with deployed revision identity.
