# R2.49 FINAL — original QA disposition register

Reviewed against the 67 numbered findings in Climate_Analyzer_English_QA_Parts_01-04.pdf (52 annotated pages). Baseline e7520d990ad16aa83eef87a92b6a8c950c4cb61c: 22/22 workflows passed before this patch. The PDF explicitly does not independently recalculate numerical algorithms. Source evidence below is not a new browser run. Confirmed defects are corrected in this commit; their acceptance remains subject to new CI and browser qualification. No production admission is claimed.

| ID | Original finding | Disposition | Evidence / action |
|---:|---|---|---|
| 1 | Source terminology | ALREADY CORRECTED | Source catalog source.intro names all source modes; capitalization is localized. |
| 2 | Thousands separators | ALREADY CORRECTED | statistics._fmt_number and p6_dashboard._fmt group English headline quantities; display-only formatting. |
| 3 | TMY chronology | ALREADY CORRECTED | p6_dashboard.select_overview labels TMY timestamps as reference calendar; extreme_date_display suppresses synthetic year. |
| 4 | Tropical night definition | CONFIRMED DEFECT — CORRECT | Overview now uses p4_extremes.day_indicators (complete day Tmin ≥20 °C); separate strict nighttime-hour threshold retains >20 °C. Both definitions are explicit. |
| 5 | Temperature ranges | ALREADY CORRECTED | Overview decision indicator text uses independent temperature and humidity limits; preserve boundaries. |
| 6 | Extreme-day labels | ALREADY CORRECTED | app.render_calculated_epw_statistics applies i18n.overview.table_display to all extreme tables; raw keys retained internally. |
| 7 | Dataset identity | ALREADY CORRECTED | app.render_overview receives active_file.name; select_overview displays source identity and reference calendar. |
| 8 | Negative zero | ALREADY CORRECTED | i18n.formatting.format_number removes rounded negative zero; statistics._fmt_number now uses it as well. |
| 9 | Month wording | ALREADY CORRECTED | temperature_findings profile position uses full English month names and correct preposition; dashboard month-axis label is Month. |
| 10 | Wind classification | CONFIRMED DEFECT — CORRECT | statistics removes duplicated degree unit. Rose uses >0 paired speed and right-closed classes (0,1]; low-speed summary uses <1 and dominant-sector minimum 0.5. Different denominators/criteria retained, not forced equal. |
| 11 | Degree methodologies | SCIENTIFICALLY JUSTIFIED — NO CHANGE | HDD18/CDD26 differ from indoor-reference HGT/KGT. degree_metrics independent reference tests; dashboard and detailed UI use 26/26 cooling defaults. Do not equate indicators. |
| 12 | Number formatting | ALREADY CORRECTED | p6_dashboard uses grouped format_number for candidate counts and UTCI classified hours. |
| 13 | UTCI assumptions | SCIENTIFICALLY JUSTIFIED — NO CHANGE | UTCI is screening with prescribed MRT and wind factor, not actual radiation exposure. Retain qualified domain and reference test. |
| 14 | Provider list | ALREADY CORRECTED | source.intro lists GeoSphere Austria, DWD and MeteoSwiss. |
| 15 | Method identifiers | ALREADY CORRECTED | provider.point_intro_full describes elevation-correction equations and complete station-year donors. |
| 16 | Validation claims | ALREADY CORRECTED | provider.point_build_guidance explicitly distinguishes completeness checks from independent local accuracy/production readiness. |
| 17 | Future climate identifiers | ALREADY CORRECTED | provider.f1_mk, f1_collocated, f1_surface and base_needed use readable source assumptions; technical codes remain metadata. |
| 18 | Seasonal definitions | ALREADY CORRECTED | i18n.overview.season_grouping_text enumerates actual represented months; formatted_summary_display groups Hours. |
| 19 | Extreme-day ranking | ALREADY CORRECTED | Overview extreme_day_summary ranking labels and localized extreme-table headings identify ranking criterion. |
| 20 | Ground-temperature modes | ALREADY CORRECTED | source_parity_ui uses ground_temperature.epw_header_model_comparison at exact depths and MONTH_LABELS, no integer-month KeyError; baseline CI passed. |
| 21 | Ground chronology | ALREADY CORRECTED | app.render_ground_temperature_page uses ground.reference_year for EPW reference calendar instead of source-year claim. |
| 22 | Table fields | ALREADY CORRECTED | source_parity_ui._render_ground_with_epw_header uses explicit localized month/depth/temperature/source headings. |
| 23 | GIF units | ALREADY CORRECTED | ground_temperature animated GIF uses ground.axis_temperature in locale catalog; prior hardcoded degC retired. |
| 24 | Heatmap interpretation | ALREADY CORRECTED | temperature_findings describes lowest/highest selected cell statistic; humidity_findings handles extrema and calendar date labels. |
| 25 | Circular contrast | BROWSER VERIFICATION REQUIRED | Circular radial text contrast is visual, not circular numerical mean; check both orientations against actual colours and viewport. |
| 26 | Duration legend | ALREADY CORRECTED | duration_chart uses named sorted-duration axis and temperature_findings concise quantile narrative. Trace naming/legend rendering merits browser smoke. |
| 27 | WebGL | BROWSER VERIFICATION REQUIRED | Duration curve may use WebGL depending on trace payload/browser; do not remove accelerated path based on one unsupported environment. |
| 28 | Month labels | ALREADY CORRECTED | temperature_findings uses calendar.month_name and localized full month names for box/violin medians. |
| 29 | Occurrence wording | OPTIONAL — NO CHANGE | Disjoint-class explanatory context is useful; existing occurrence_table defines nonoverlapping classes and provenance. Further stylistic shortening is optional. |
| 30 | Variability overlays | OPTIONAL — NO CHANGE | Daily-profile small multiples are available; retain overlay/bands for comparison. No numerical defect shown. |
| 31 | Daily profiles | BROWSER VERIFICATION REQUIRED | Verify selected profile range and variability-band wording matches actual representation; source interpretation describes pooled month-hour statistic. |
| 32 | Wet-bulb provenance | ALREADY CORRECTED | app marks EPW calculated_wet_bulb; humidity_findings labels calculated hourly values and derives wet-bulb depression. |
| 33 | Day ticks | BROWSER VERIFICATION REQUIRED | Tick collision depends on actual width, responsive axes and figure renderer; verify 350/365 at target viewport. |
| 34 | Seasonal amplitude | ALREADY CORRECTED | extended_visualization.amplitude_figure groups single-year Seasonal by calendar_profile_slot, rather than five chronological bins. |
| 35 | Annual marker | BROWSER VERIFICATION REQUIRED | Single annual marker and y padding need actual chart geometry; single-value interpretation already implemented in temperature/humidity findings. |
| 36 | Date formatting | ALREADY CORRECTED | period-display and i18n formatting supply explicit date labels rather than raw numeric dates; verify rendered English wording during smoke. |
| 37 | Threshold titles | ALREADY CORRECTED | residual_findings.temperature_threshold_figure includes criterion and aggregation in title and seasonal axis. |
| 38 | Night eligibility | ALREADY CORRECTED | temperature_threshold_figure passes explicit night scope to observation_probability; reference test validates 10 eligible and 9 qualifying hours. |
| 39 | Cooling defaults | ALREADY CORRECTED | Degree-hours and degree-days menu label, 26/26 UI default and independent indoor/limit definitions in app._render_temperature_degree_days. |
| 40 | Aggregation control | ALREADY CORRECTED | Cumulative profile hides aggregation control and displays month-end explanation in app._render_temperature_degree_days. |
| 41 | Event units | ALREADY CORRECTED | p4_ui.temperature_panel renders translated event column units, human dates and peak definition; new metadata includes K d. |
| 42 | Ranking headings | ALREADY CORRECTED | app.render_temperature adds two localized headings and readable dates/min/mean/max columns. |
| 43 | Band geometry | BROWSER VERIFICATION REQUIRED | Profile ribbon and narrative use figure-derived band detection; verify actual min/max geometry, labels and ticks. |
| 44 | Humidity terminology | CONFIRMED DEFECT — CORRECT | humidity_findings removes 'absolute humidity ratio'; preserve canonical mass basis and use precise quantity names. |
| 45 | Precision | CONFIRMED DEFECT — CORRECT | humidity_findings formats specific volume/density at 3 decimal places across chart narratives, retaining underlying values. |
| 46 | Pressure units | CONFIRMED DEFECT — CORRECT | humidity_findings groups pressure readings in Pa rather than changing units unilaterally; 3-decimal density/volume only. |
| 47 | Occurrence descriptions | OPTIONAL — NO CHANGE | Retain class boundary/reference explanation where scientifically informative; remove redundant prose only if no information is lost. |
| 48 | Season abbreviations | BROWSER VERIFICATION REQUIRED | Ridgeline seasonal tick/legend display requires browser review; underlying calendar membership retained. |
| 49 | Psychrometric notation | SCIENTIFICALLY JUSTIFIED — NO CHANGE | T–d and i–d are established scientific notation; existing axes and interpretation explain the quantities. English axes interpretation now says humidity ratio explicitly. |
| 50 | Legend clipping | BROWSER VERIFICATION REQUIRED | Psychrometric legend and label clipping are responsive visual issues; check current chart_presentation at review viewport rather than blindly shrinking plot. |
| 51 | Negative enthalpy | CONFIRMED DEFECT — CORRECT | app.render_humidity uses full enthalpy/humidity extrema for defaults (UI bounds preserved) and reports exact paired states outside chosen axis limits. |
| 52 | Development wording | CONFIRMED DEFECT — CORRECT | psych.grid_note explains T–RH bins and projected geometry without development language. |
| 53 | Overlay interpretation | ALREADY CORRECTED | app passes show_overlay=show_givoni; humidity_findings and i18n.humidity.psych_finding condition overlay sentence on actual state. |
| 54 | WebGL psychrometrics | BROWSER VERIFICATION REQUIRED | Both psychrometric point views use WebGL; browser-specific failure must be reproduced before changing high-volume rendering. |
| 55 | Zone overlaps | CONFIRMED DEFECT — CORRECT | app.render_bioclimatic_report identifies greatest qualifying duration, not area; table has strategy, duration and share labels, one decimal; overlapping strategy totals remain additive zone-hours. |
| 56 | Moisture titles | CONFIRMED DEFECT — CORRECT | app.render_humidity appends actual comparison and threshold unit to localized title without changing the strict threshold. |
| 57 | RH inequalities | SCIENTIFICALLY JUSTIFIED — NO CHANGE | Moisture threshold >80% and persistence ≥80% are deliberately different, now explicit in title/control. Do not silently harmonize inequalities. |
| 58 | Moisture units | CONFIRMED DEFECT — CORRECT | p3_ui.moisture_panel uses Representation, target dry-air unit, flow/target in title, water-mass table labels. |
| 59 | Moisture duration | CONFIRMED DEFECT — CORRECT | Duration ledger labelled ranked duration; independent ranked curves explicitly distinguished from simultaneous loads. |
| 60 | Raw variables | CONFIRMED DEFECT — CORRECT | charts.scatter_chart maps month_index to named month classes; shared humidity variable selectors retain compatible selections across representations. |
| 61 | Probability terminology | CONFIRMED DEFECT — CORRECT | Binned distribution label states probability mass rather than density; shared selectors retain all supported quantity pairs; distinct axes required. |
| 62 | Condensation | CONFIRMED DEFECT — CORRECT | p3_ui.condensation_panel identifies reference surface and true margin, highlights zero, explains threshold equality; table labels specify surface versus outdoor dew point. |
| 63 | Event tables | CONFIRMED DEFECT — CORRECT | p4_ui persistence table labels, units and last qualifying interval convention; metadata export retains provenance with zero event rows. |
| 64 | Event timeline | CONFIRMED DEFECT — CORRECT | Event timeline shows explicit qualifying-event intervals legend and threshold input units; browser tick spacing remains part of visual smoke. |
| 65 | Severity | ALREADY CORRECTED | event_severity.bubble_figure/bubble_note define area as integrated excess, zero-excess marks, directional extreme; p4 event export now supplies per-quantity units. |
| 66 | Histogram | CONFIRMED DEFECT — CORRECT | p4_ui bins sparsely spaced exact durations using data-derived Sturges widths; counts conserved; longest duration grouping improved. |
| 67 | Surface moisture | CONFIRMED DEFECT — CORRECT | threshold_sensitivity.figure uses one surface-specific interpretation in all locales; reference units, valid-hours denominator, change and percent semantics, and exposure-only scope. |

## Residual production integration

- **Interannual probability:** aggregations.interannual_probability separates pooled exposure from equal admitted-year probability, omitting years with no valid observations. extended_visualization.occurrence_table normalizes each observed year-month before equal-year-month averaging; chronological mode normalizes each chronological month. Retain those distinct documented interpretations; new independent unequal-coverage reference test.
- **Passive climate strategies:** decisions._passive_strategy_masks already distinguishes unknown from known unsuitable states and accounts for native duration. Night/day reference had only a sample-count completeness check; now delegates to the existing daily_stats exact-coordinate and valid-value routine, excludes unsupported coarser native cadences from night screening. Daytime as known unsuitable in overall strategy census is distinct from candidate-night-only dashboard denominator. Tests protect off-grid day rejection and preserved valid reference.
- **Historical wrappers:** source_parity_longterm_hotfix still replaces chronological daily/weekly/monthly/annual reductions by the DST-safe local-calendar period-start versions; hourly, seasonal and calendar-profile routes defer to canonical functions. They preserve sums and observed statistics but intentionally change period label origin. Added direct value-parity reference test for all four calendars across DST. Keep the compatibility adapter and do not silently change its date coordinate semantics until integration/browser parity is established. Global override inventory is not proof of numerical defect.
- **Native cadence:** fixed source cadence weights only present observations; gaps do not imply additional exposure. Nonuniform sample durations are not admitted as interchangeable with regular source frames. Exact native variable-duration support was not introduced without a corresponding provider contract.
- **Event exports:** canonical CSV values/columns stay numeric and language-independent. Separate JSON metadata download is authoritative for empty tables (no invented observation row); populated CSV includes quantity-specific severity, comparator and population columns.
- **Scientific preservation:** overlapping strategy zones, negative enthalpy, inclusive saturation, distinct degree methodologies, UTCI screening, and optional variability bands are retained.

## Admission

All 67 findings assigned exactly one disposition. The 22/22 baseline is not the final CI result. Browser-dependent entries remain explicit blockers for visual acceptance; verify the amended PR in the qualified browser and do not merge on source inspection alone. Do not launch additional release phases.
