# F2.6 HF1 — EPW chronology and documented reference period

Original user-supplied fixture: AUT_ST_Graz.AP.112400_TMYx.2004-2018.epw
(Climate.OneBuilding.Org / NCEI ISD, WMO 112400). Retained byte-for-byte
in compressed test fixture `tools/climate_analyzer/tests/fixtures/f26_hf1/graz_tmyx.epw.gz`.
Original SHA-256: `8cb0ffa660b155f616fe249e0b6ea01714c4a8090af4c1ef7ce61a8758e307c1`.

Audit: 8,760 complete ordered hour-1–24 records, uniform minute 0;
the original hour sequence is not shifted. Header explicitly documents 2004–2018
(15 years), and every row agrees with the 12 declared source-month years.
All required F1 weather fields lie inside the existing physical bounds,
and neither dew-point nor diffuse/global radiation comparisons fail.

**Remaining source blocker:** 265 positive liquid-precipitation rows have
accumulation duration 0 (first line 226), not a verified hourly period.
The EPW specification describes field 34 as accumulation duration in hours.
A supplied matching original hourly RAIN companion is accepted only when
its complete 8760/8784 numeric m/h records match every original EPW rain
amount after unit conversion; the source is user-supplied, not independently
validated. The bytes/hash are retained for offline replay. Nonzero
durations other than one hour remain inadmissible. No fabricated rain,
silent duration replacement, snowfall inference or zero-filling is used.
The regression's synthesized matching companion is explicitly test-only,
and does not qualify the original missing source evidence.

The documented EPW period is automatically bound to the NASA request.
Historical years 2004–2014 use the historical branch, and 2015–2018 use
the selected SSP. Undocumented representative files require explicit
source-period evidence in Advanced settings; row-year extrema are not
a period declaration. Known source pressure/water assumptions and
liquid-rain proxy confirmation are retained in Advanced settings.
The original file remains blocked until matching hourly rain evidence exists.

Provider: https://climate.onebuilding.org/sources/
EPW field definitions: https://energyplus.readthedocs.io/en/v26.2.0/auxiliary-programs/auxiliary-programs.html
