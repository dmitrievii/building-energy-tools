# R2.42D — DWD native daily product expansion

Independent branch from R2.41 FINAL. 7 official products, 44 fields (30
additional fields). Source documentation:
- https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/
- official DESCRIPTION_obsgermany-climate-daily-soil_temperature_en.pdf,
  DESCRIPTION_obsgermany-climate-daily-solar_en.pdf,
  DESCRIPTION_obsgermany-climate-daily-more_precip_en.pdf, and water_equiv
  DESCRIPTION_f62e277b-00f5-4be8-95a4-0c598d869e5a_en.pdf (v24.3).
- https://wetterdienst.readthedocs.io/en/latest/data/provider/dwd/observation/daily.html
  weather field descriptions (secondary; official spreadsheet not inspected).
  Weather event code dictionaries and exact historical ZIP schemas require
  live reconciliation. No numeric event counts or inferred event duration.

Legacy unprefixed KL IDs retained; new product:code IDs prevent cross-product
collisions including SH_TAG and QN_6. Station list, archive envelopes, optional
QC and partial requests remain independent; native day labels and leap dates
preserved. Daily solar ST row archives use official station date bounds, not
a historical-only completed-QC claim. Weather metadata list taken from official
recent directory (no recent measurements). Soil temperature depths 2/5/10/20/50
cm; published daily value, not inferred common averaging window. Solar energy
J/cm² -> Wh/m², sunshine h -> s, both extensive. Snowpack depth, sampled depth,
water equivalent and fresh snow depth are published values, not precipitation
totals. Categories (including legacy RSKF) use original report labels and
counts; no scalar arithmetic. Generic canonical explorer and compare use
native calendar coordinates; no hourly reconstruction. No new provider tabs.

Existing seed remains readable; nonblocking refresh is forced when daily
product manifest incomplete. New bundled seed not yet created. Real source
gate attempts all 44 fields with appropriate historical sample years; missing
witnesses or schema discrepancies remain blockers. Dedicated live browser
new-field proof and dynamic multi-depth profile integration require combined
R2.42 qualification. No merge or deploy.
