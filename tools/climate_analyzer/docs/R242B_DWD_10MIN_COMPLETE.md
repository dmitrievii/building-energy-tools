# R2.42B — DWD native 10-minute source completeness

Based independently on R2.41 FINAL while R2.42A is qualifying.
Evidence: official 2024-03-29 v24.03 DWD dataset descriptions for
air_temperature, extreme_temperature, extreme_wind, precipitation;
R2.41 live sample header artifact 15947101434; official historical
directory listings. Six documented production products, 22 selectable
fields (previous 4 products, 11 fields). 11 additional source fields:
TM5_10, TD_10, TX_10, TX5_10, TN_10, TN5_10, FX_10, FNX_10, FMX_10,
DX_10, RWS_IND_10. QN, IDs and eor are not physical parameters.
wind_test is explicitly excluded from production pending independent
schema and measurement-method evidence; SLA_10, SLO_10 and duplicate
FF_10/DD_10 remain documented as unresolved test product fields.

TD_10 has a distinct calculated-dew-point identity. FMX_10 is not FX_10
or mean wind. DX_10 remains paired direction, not scalar mean or
distribution. RWS_IND_10 original report code, meaning dependent on QN;
category time markers and counts, not a histogram/duration of numbers.
Common canonical reference explorer for numeric fields, native 10-minute
calendar labels; no unqualified hourly heatmap or reconstruction.
Compare Climates uses common labels only without asserting physical
equivalence; nominal/circular fields do not use scalar ranking.
Quality group selection and partial requests retained. Existing catalogue
seed remains usable; a missing product manifest triggers background
refresh via existing startup machinery. Updated bundled seed itself is
not included in this stage. Six historical products and representative
archive samples to be verified in live CI. No proof of universal station
or time coverage; no automatic merge.
