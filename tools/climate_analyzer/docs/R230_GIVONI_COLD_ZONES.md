# R2.30 — cold-end continuation of Givoni-Milne-style strategies 6 and 7

This is a user-directed extension of the existing manually mapped climate strategy guide, not a new standardized comfort or heating-load model.

- Temperature domain extends from −10 to −40 °C for zones 6 and 7 only.
- Zone 6 (humidification): the newly added upper boundary from −40 to −10 °C follows the exact 20% RH curve of the active reference pressure and existing water/ice convention. The lower boundary is d=0. The previously defined warm-side polygon is retained.
- Zone 7 (conventional heating): the cold region is bounded by d=0 and the exact saturation curve, with the original upper temperature limit +1.5 °C. Replace the previous 0.998 visual clipping for this zone alone, so saturated states are included. Other zones retain their original definitions, colors and clipping.
- Both charts share one T-d path; i-d transforms it using the existing moist-air enthalpy relationship. The UI temperature slider already admits −40 °C. The i-d enthalpy slider now admits −50 kJ/kg to avoid clipping that cold end; adaptive defaults are retained. Automatic construction guides include cold data when needed.
- The zone duration table now receives the same reference pressure as the displayed single-climate chart. It classifies original plotted source-derived moisture coordinates, not rewritten weather states. Exact cold membership uses the same boundary functions as the renderer, with inclusive endpoints. Strategy zones may overlap, including zones 6 and 7. Durations remain native-interval hours.
- Existing report/Atlas and comparison rendering use the shared geometry builder. No change to measured climate data or scientific heatmap/station features.
- Qualification: numerical boundary and inclusion tests, pressure/source convention, legacy warm geometry, T-d/i-d parity, four-language report clone and static PNG/SVG/PDF generation, Python 3.12 and 3.14. Live production verification follows only after admission.
