# R2.34D-Q — DWD candidate qualification

Parent: 9f592dfe50aaa103925903fa6b7867574a393240. No merge or deployment. The frozen transport dwd.py and dwd_time.py remain byte-identical.
Annual KL units and report QN groups are corroborated by the Konstanz municipal open-data dictionary (DWD source), Leipzig's published schema and the Wetterdienst annual registry. The original DWD annual format PDF was not found. QN codes are not interpreted as per-observation flags or proof of homogeneous data.
Sources:
- https://www.govdata.de/suche/daten/historische-wetterdaten?ids=2f74b20f-40f8-4cd6-b944-00f6a3242d9d&ids=68f0f4e1-ac8d-4cfb-9d30-1daea0c4e3f3
- https://opendata.leipzig.de/de/dataset/jahresdurchschnittstemperaturen/resource/62d8dd30-311d-4e06-89bd-38f2931cd8e8
- https://wetterdienst.readthedocs.io/en/latest/data/provider/dwd/observation/annual.html
- https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/annual/kl/historical/

Annual 11 fields: cloud cover 1/8; temperatures °C; wind force Bft; maximum gust m/s; sunshine h; precipitation mm. QN_4 for non-precipitation, QN_6 for precipitation. No conversion of Beaufort to velocity; no liquid precipitation alias. Live same-station 2024 diagnostics compare complete finite periods only; numerical equality is not scientific equivalence and never enables aggregation.

Restore existing GeoSphere hourly resource context in DWD candidate mode (the resource selector itself was already outside this route), carry forward qualified HF3 React Aria filter handling, use named request arguments and explicit fixed-cadence coverage start. New browser gate exercises actual DWD country/dataset selection, exact station 00044, five resolution controls, persistent map highlight, four locales, annual load and CSV. Failures retain real diagnostics. The independent full regression runs on both Python versions; no inherited failures are reclassified as passed. The previous PR #170 seven failures need reconciliation against this branch; it is not assumed they are identical. Candidate admission is conditional on all gates and does not authorize deployment or full physical analysis.
