# R2.34B-Q — controlled GeoSphere runtime qualification

Status: candidate only. No production admission, no change to main, PR #169 or #170.

## Implementation
- Both fixed-cadence and native-monthly transports now accept an explicit
  strict_identity flag. Every raw successful response must contain exactly one
  feature with the explicitly requested native station ID. Missing, mismatched,
  duplicate or extra features fail closed; the legacy parser default is retained
  for the production path until qualification.
- The common source_parity_ui fetch_for_resource boundary dispatches through
  the new provider registry when IGE_R234B_UNIVERSAL_GEOSPHERE=1. It uses the
  existing resource metadata and committed flag selection. The old path remains
  default and candidate errors never fall back silently. Existing activation,
  catalogue selection, localization, progress and report engines are retained.
- For runtime requests, original inclusive API dates are preserved exactly.
  The metadata sidecar records a half-open envelope of native reference labels,
  including complete calendar labels for monthly data. The original UI date
  selection is recorded independently. This is not a measurement-boundary
  assertion and does not change the monthly or fixed-cadence query planner.
- Compact serializable metadata is attached to the existing returned DataFrame
  only at the opt-in runtime boundary. No second active dataset is retained.

## Qualification
- Local R2.34A contract suite: 12 tests and 4 subtests passed (Python 3.13.5);
  local source blobs match R2.34B contract sources, unchanged in this stage.
- R2.34B and R2.34B-Q tests exercise real builders, planners and parsers using
  deterministic network fixtures, including byte-value/frame equality, missing
  values, flags, request dates, metadata and selector routing.
- The opt-in live tests retrieve a small sample per resource, then replay
  exactly the same decoded response through the original numerical path.
  They print station, record count, source URL and SHA-256 of decoded payload.
  They fail if metadata, strict identity, numerical equality or numeric
  coverage is not established.
- The dedicated branch workflow runs contract and fixture gates under Python
  3.12 and 3.14; live same-payload parity and complete legacy scientific suite
  run after the targeted gate in the 3.14 job. These are submitted gates,
  not verified PASS results.

## Admission blockers
- Current R2.33 baseline qualifications have not completed. Do not merge this
  candidate before the parent is admitted and the candidate gates pass.
- The new route consolidates data acquisition and binding, not the entire
  legacy Streamlit UI wrapper chain. Existing resource overlays, request
  surfaces, cached catalogue and presentation wrappers remain. Do not remove
  them until real-app cross-resource browser, locale, memory, report/export,
  session isolation and source activation equivalence are demonstrated.
- Strict raw identity must be validated on live provider responses. The
  candidate does not infer actual observation windows or historical time
  regimes, and original raw timestamp strings are not retained by legacy
  parsers. Calendar metadata does not resolve those scientific questions.
- An explicit failure on ambiguous legacy canonical aliases is intentional.
  A fully native-ID based request UI must remove that ambiguity before
  universal production activation.
- No full regression or live PASS claimed while CI is queued or incomplete.
