# R2.28 HF1 — Real climate legend recovery

The R2.28 production screenshot shows a full original physical temperature colourbar rather than the data-aware interval. Prior synthetic browser qualification did not cover the real localized explorer. Two independently reproducible vulnerabilities are addressed:

- Plotly 6 serialized numerical arrays can remain dtype/bdata/shape mappings. Treating them as ordinary NumPy inputs silently produces no admitted values. Decode only numeric supported types, preserve source data and support encoded coordinates.
- A long-lived Streamlit worker can retain pre-release presentation modules and the old global wrapper. Verify loaded presentation source identity and rebind a stale wrapper to the original callable without accumulating nested wrappers. A disk-source fingerprint alone is not proof of active renderer identity.

The report and website final presentation boundary recover a missing legend for explicitly continuous canonical explorer figures. Original palette, domain, geometry and scientific fields are unchanged. Existing categorical and angular admission rules remain intact.

Qualification: checked-in Graz 2021 EPW and actual Climate.OneBuilding Singapore Changi TMYx 2009–2023 (download recorded by SHA-256); real chart builders, EN/DE/ES/RU, Cartesian tiles/contours/hybrid, circular tiles, filters, monthly/day aggregation, serialized report restoration and visible real-app DOM colourbar assertions. External dataset retrieval and actual deployed-runtime confirmation are separate gates; no production admission until evidence is reviewed. PNG/SVG/PDF rendering and broader catalogue coverage still require evidence from existing integrated workflows and follow-up checks where necessary.
