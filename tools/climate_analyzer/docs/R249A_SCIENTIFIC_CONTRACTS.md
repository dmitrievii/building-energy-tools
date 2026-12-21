# Scientific definition index

This index references existing authorities; it is not a second calculation registry.

| Contract | Authority | Definition |
|---|---|---|
| Variable units and aggregation | climate_model.CANONICAL_VARIABLES | Canonical physical unit and aggregation; not proof of measurement origin |
| Dataset provenance | climate_model.ClimateProvenance | Provider, dataset, source format and reference |
| Calendar | climate_model.ClimateTemporalMetadata | Native cadence, calendar, timezone, interval semantics |
| Wet bulb | app EPW derivation route | EPW has no native wet bulb; calculated_wet_bulb marks derivation |
| HGT/KGT | degree_metrics.degree_metric_table | Strict eligibility limits and independent indoor references; signed cooling differences preserved |
| Wind occurrence | extended_visualization.occurrence_table | Zero separate, positive upper-inclusive classes, invalid observations excluded |
| Night threshold | residual_findings.temperature_threshold_figure | 20:00–06:59; strict T > 20 C; valid nighttime records denominator |
| UTCI | p3_comfort.utci_values / utci_frame | Domain-limited equivalent temperature; explicit MRT and 10 m wind assumptions |
| Moisture mass | p3_comfort.moisture_loads | Outdoor volume divided by dry-air specific volume, integrated over native duration |
| Saturation margin | p3_comfort.condensation_margin | Surface temperature minus dew point; zero is saturation boundary, not accumulated water |
| Joint distribution | p4_extremes.joint_density | Paired valid observations; fixed-width cell probability mass, not density |

## Provenance admission

Do not infer measured status from a variable name, dataset type or numerical availability. Native supplied values, calculated values, interpolated values and generated values require source-specific evidence. Where origin metadata is absent, report unknown rather than assume measurement. Dataset provenance alone does not establish per-variable origin.

## Qualification

Reference cases in tests/test_r249a_scientific_contracts.py are pending CI. This index documents inspected source semantics, not independent normative certification. Provider-by-provider origin coverage and live UI verification remain open.
