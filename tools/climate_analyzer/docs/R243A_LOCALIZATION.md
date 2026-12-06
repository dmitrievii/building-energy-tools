# R2.43A — Universal Measured Variable Localization

R2.42 qualified analytical routing, not language coverage. Unknown canonical IDs
previously fell back to the provider description, including daily GeoSphere
tl_i / tl_ii / tl_iii in English, Spanish and Russian sessions. The chart path
also preferred a raw display_name in some native fields.

This stage adds explicit meteorological phrase vocabularies and structured
source qualifiers for GeoSphere and MeteoSwiss; existing canonical DWD names
remain authoritative. One localized name function is used by measured table,
shared analytical selector and native calendar selector. Native IDs, units,
statistical identities, actual observations and time semantics are unchanged.
The source description remains available for provenance. No online translation
service is used. Unknown source vocabulary is not guessed; the census lists it
as missing and fails until all admitted source identities have four labels.
The initial implementation is not declared complete before CI evidence.

## HF1

Initial run 47651171800: GeoSphere 425/425, DWD 194/195, MeteoSwiss 281/281. RSKF loaded-field quantity dwd_daily_kl_precipitation_form lacked the explicit alias present on the selection table. Both regression jobs failed exclusively in PDF report tests because pdftotext was absent (2349 passed, 2 failed per runtime). Add exact four-language alias and install poppler-utils; retain all report tests. Merge qualified R2.43B production main d6c4ed6f89fc427cd44316e1d19b06313b21cd98 as a real parent, preserve its full filtered CSV and chart-only temporal envelope. Combined source term/edge regression added. Requalification required; no production merge claimed.
