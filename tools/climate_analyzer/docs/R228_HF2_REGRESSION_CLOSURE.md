# R2.28 HF2 — regression closure

HF1 evidence: 12/17 workflows pass; the real app successfully rendered Graz in EN and DE, including tiles, contours and hybrid. The first ES case timed out with a correct cropped legend but a mismatch between the radio selection and contour geometry. The screenshot and browser JSON are available in HF1 artifact 15594705517.

Fixes:
- Exclude only the dynamic legend carrier from calendar-series coordinate discovery. Its repeated anchor coordinate is not a scientific data series. Restore leap-year, partial-year and ISO-week report geometry.
- Preserve the scientific palette audit signature by classifying the invisible legend as a presentation-only channel and checking its explicit scale, opacity and bounds separately. Existing scientific heatmap/contour signature checks remain unchanged; dedicated real-data RGB parity tests remain mandatory.
- Register every per-chart localized heatmap preference with the canonical stored value as its explicit native default, returning the canonical value rather than an uncommitted widget result. Browser qualification now verifies committed geometry across locale changes, waits for the selected radio, and captures actual DOM/Plotly state on failure.
- Preserve HF1 runtime and serialized numerical-array recovery.

Admission requires all integrated CI workflows, real Singapore and Graz visible colourbar qualification, and eventual deployed-runtime verification. The five HF1 regression failures are not waived. R2.29 station selection is excluded.
