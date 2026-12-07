# R2.44C — Universal download progress and measured service relocation

Baseline: R2.44B main e587bf6af2f4e98c6537ee944fa97e8580d5841f.

- A request-local, thread-local progress presenter is created under the clicked
  measured load button, before memory admission. It is not retained in provider
  metadata caches or shared across sessions.
- GeoSphere 10-minute/hourly/monthly/daily/annual paths publish the existing
  exact root batch counts (retry/split does not increment a completed batch).
  Explicit prior provider callbacks are preserved. DWD fixed and all native
  calendar product paths count only selected overlapping archives. MeteoSwiss
  counts the actual chosen assets; completion means a parsed asset, not a byte
  or estimated number of observations. Unknown counts have a running status
  without a fictional percentage. Network/parse errors remain errors.
- Data retrieval completion is separate from checking and activating the
  dataset. Mark success only after successful activation; preserve R2.44A
  admission checks and source transaction semantics.
- Four localized status sets. No forced sleep, no polling, no provider-specific
  selector and no global callback mutation.
- Remove full station-year EPW audit from ordinary measured source forms.
  Service & Diagnostics exposes it on demand for the selected GeoSphere
  station, using the original strict hourly source request and result contract.
  Opening Service alone does not download the station year.
- Relocate catalogue/network counts, age, refresh state and technical failures
  to a single compact service receipt, never retaining catalogue objects.
  Ordinary UI retains a concise source-unavailable warning. Catalogue age is
  advanced from the last observed receipt; refresh state is a last observation.
  Historical test-only census receipts remain gated by qualification flags.
- Preserve catalogue persistence, map/search and variable selection behavior,
  physical calculations, canonical interfaces, and R2.44A/B memory/acceleration.

Qualification retains all 17 previous gates, adds unit contracts for all
four languages and all three providers, actual source emitter forwarding,
safe refusal/error paths and lazy service placement. Existing real browser
tests now require the station-year audit to be absent in normal forms and
available through Service, and verify completed actual provider counts after
activation in AT/DE/CH. Long-term synthetic tests remain unchanged. No claim
of hosted deployment or successful qualification before CI evidence.
