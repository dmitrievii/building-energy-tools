# R2.25 — Automatic browser language detection

Candidate only until unit and actual browser checks pass.

- Resolution: saved manual browser preference > ordered navigator.languages > English.
- Initial server render provisionally uses browser Accept-Language, respecting quality weights. The zero-height same-origin Streamlit component then hydrates the preference and browser locale. A brief provisional-language render is possible.
- Only a five-value preference (auto/en/de/es/ru) is stored under `ige.climate-analyzer.language.v1` in origin-scoped localStorage. No IP, geolocation, external service, cookie or raw browser language list is transmitted by the component.
- Manual choice is immediately effective in the current session; revision acknowledgements prevent stale initialization from overriding a click. Automatic follows the browser. When storage is unavailable, the current session still works but persistence cannot be guaranteed.
- Language selector retains the compact flag/code and uses a localized Automatic option. Existing canonical locale state continues to drive chart, navigation and report presentation. Existing report snapshot semantics, scientific algorithms and climate selection are unchanged.
- Storage is per browser profile and origin, not account-wide. Cross-tab live synchronization is not promised; fresh sessions restore the saved choice.
- Qualification: pure negotiation tests, legacy shell and core regression, real Chromium first visits, language fallback order, manual override, reload, new tab, automatic restoration, and mobile. No production admission before evidence review.
