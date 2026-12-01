# R2.25 HF1A — Browser qualification environment compatibility

Qualification-only recovery, on the existing HF1 candidate PR #154.

## Previous evidence

Run 46720309996 at candidate commit 390019e9aacc23a9f7f9c012f59cbd8d5d6cf890:
- Chromium light (job 142903605236): 20 responsive SVG cases and 30 browser preference checks passed.
- Chromium dark (job 142903605029): 20 responsive SVG cases passed.
- Unit and regression groups: 18 unique checks passed.
- Firefox and WebKit: installation failed because the ubuntu-latest runner resolved to Ubuntu 26.04, unsupported by Playwright 1.55.0. No application cases executed.

## Recovery

Pin Ubuntu 24.04; retain Playwright 1.55.0 and the original application, SVG assets, browser test script and scientific dependencies unchanged. Run only the two missing browser matrix entries (Firefox light and WebKit light). Capture the OS and Playwright version and assert that each summary includes all 20 locale/viewport combinations and positive SVG and interaction evidence.

The previous 88 unique successful checks can be reused only if the diff from the previously tested candidate is restricted to this CI workflow and this evidence note. Final qualification requires the missing 40 responsive cases, successful jobs and evidence review. Physical Windows/macOS/iOS devices remain outside this Linux browser-engine test scope. Do not merge until the gate is reviewed.
