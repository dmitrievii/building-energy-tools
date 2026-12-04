# R2.33B HF2B — hourly DWD candidate admission

## Scientific contract

- ST source: DWD hourly solar v24.03, [official dataset description](https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/hourly/solar/DESCRIPTION_obsgermany_climate_hourly_solar_en.pdf).
- MESS_DATUM is a minute-resolved reference label; MESS_DATUM_WOZ is local true solar time. The English specification does not define the precise UTC measurement window. Nearest-hour alignment is a reference-label approximation, not physical integration over UTC hours.
- A record at HH:mm is assigned to the nearest full hour (half-hour ties go forward); signed residual minutes and original labels are preserved. No splitting, interpolation, or modification of irradiation beyond unit conversion. Colliding reference labels fail closed. Calendar filters act on reference labels, not exact measurement intervals.
- Approximate ST radiation is admitted only for observation displays and observed period totals. The exact shading route is disabled, and approximate radiation is excluded from coupled solar analysis frames. No claim of exact UTC-interval parity.
- J/cm² to Wh/m² factor = 25/9. -999 is missing, never zero.
- For historic hourly station-parameter time metadata, explicitly encoded MEZ or documented eMD temperature/humidity MEZ (MD) is shifted by one hour; UTC is retained. Conflicting spans, ambiguous old MEZ and WOZ are not converted. Modern unknown UTC remains a candidate assumption, not a fully qualified historical clock.
- Independent clock reference: [Wetterdienst time-zone notes](https://wetterdienst.readthedocs.io/en/latest/data/time_reference.html). Its observed station-specific exceptions are not imported as a general MEZ rule.

## Admission gates

1. Synthetic identity, unit, missing data, clock-transition, collision, and energy invariants on Python 3.12 and 3.14.
2. Live archive gate across ten-minute and native hourly products.
3. Independent ST 00183 raw ZIP comparison: original values, aligned record count, energy sums, offset bound, unchanged hourly engine output.
4. Multinational browser, station selection, resolution switching, GeoSphere and existing scientific regression suites.
5. Remaining unresolved periods, solar interval alignment, per-variable metadata coverage and production browser behavior must be explicitly assessed before production activation.

No CI result is asserted by this document. Keep IGE_DWD_CANDIDATE opt-in until all required gates pass. Parent R2.33A HF1 is independently subject to admission.
