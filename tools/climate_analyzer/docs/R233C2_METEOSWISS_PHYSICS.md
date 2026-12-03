# R2.33C2 — Native physical normalization candidate

## Source authority
Official https://opendatadocs.meteoswiss.ch/general/download and
https://opendatadocs.meteoswiss.ch/a-data-groundbased/a1-automatic-weather-stations .
The provisional exact-code table was cross-checked against the hourly and monthly
Wetterdienst MeteoSwiss observation documentation. The live official parameter
dictionary and station inventory are authoritative admission inputs. Their precise
CSV header schema is not yet independently verified; unknown or ambiguous schema
fails closed and the live gate records the actual headers.

## Numerical policy
- Hourly radiation W/m² -> Wh/m² by multiplying by the actual one-hour interval.
- Monthly mean radiation W/m² -> Wh/m² by multiplying by calendar-month hours.
  This is an integral implied by the published mean, not a reconstruction of
  hourly irradiance or independent measurement of monthly energy.
- Station pressure hPa -> Pa; not QNH/QFF. Scalar speed m/s, not km/h.
- Sunshine minutes -> seconds; finite, physically bounded values only.
- Temperature min/max retains source statistics; monthly absolute extrema are
  never averages of hourly extrema.
- Total precipitation retained as provider-specific mm column until the shared
  total-precipitation contract is finalized. Do not assign to liquid-only.
- No fabricated DNI. DHI is admitted only from matching native hourly ods000h0
  with observed finite values and valid dictionary/inventory coverage.
- Native source readings remain separate from masked normalized values.
- Inventory windows and observed nonmissing values jointly control admission;
  absent or incompatible metadata is not permission to assume availability.
- Pre-2018 hourly SYNOP reference 16:00 denotes end samples 15:50–16:40;
  the corresponding physical interval is (15:40,16:40]. From 2018 it is
  (15:00,16:00]. Original reference timestamps never shift in the source frame.
  Ordinary hourly canonical dataset admission is restricted to 2018 onward.
  No hourly engine admission for mixed SYNOP records.
- Monthly frames expose calendar-month semantics and exact interval hours.
  Shared monthly UI/aggregation adapter remains C3; do not feed a nominal
  30-day resolution into the shared hourly engine.
- Overlapping identical archive rows may deduplicate; conflicting revisions
  must refuse rather than silently overwrite. Native period request uses
  inclusive reference timestamp bounds, not local-date end-of-day expansion.

## Qualification
Six synthetic C2 test methods and C1 tests run in dedicated CI; live job probes
BER, LUG, DAV, at both resolutions, requires admitted temperature and GHI, and
records per-parameter mapping evidence, source ranges and official CSV headers.
Live data, metadata schema, full station and variable inventory, pre-2018 UI
semantics, monthly aggregation/browser qualification are not yet certified.
No new shared files, app changes, provider registration, merge or deployment.
