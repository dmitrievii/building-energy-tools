# R2.23 B — Standalone translation infrastructure

Stage A passed 5/5 tests, 192 source files and 30,486 string occurrences. Stage B is not connected to the existing app. Production main and R2.22 archive remain at 480998b349834311531a5271ff64f1ccf7c468b2.

## Implemented
- Explicit session-owned locale scalar and strict en/de/es/ru locale IDs.
- Standard-library immutable catalogs, typed named placeholders, exact key and plural-form checks, duplicate JSON-key and unsafe placeholder checks.
- No process-global locale, no Streamlit import, no per-session mutable translation engine, no network/translation service. Shared cache is bounded by the four locales.
- Strict default lookup; explicit fallback for incomplete development catalogs, with missing_keys diagnostics. Whole-message English fallback uses English formatting and plural rules.
- 70 seed messages in each of four UTF-8 catalogs; 21 scientific terminology entries. Seed includes navigation, selected source/control labels, periods, seasons, statistics, quantity labels, and two dynamic demonstration messages. All remain draft or example-only. No claim of full application translation or reviewed terminology.
- Display-only numeric formatting (decimal separators, optional digit grouping), date and time presentation (English day-first to match frozen interpretations), integer plural forms and Russian one/few/many/other. Decimal count treatment is intentionally limited to the supported diagram-count use case; full CLDR compact-number and broader grammatical rules are outside scope.
- Unit symbols and physical definitions are separately recorded, source column candidates need validation before wiring. Irradiance vs irradiation, humidity ratio vs relative humidity kept distinct.
- Tests: catalogs, frozen English navigation labels, validation, placeholders, immutable shared resources, explicit fallback, numeric/date formatting, plural rules, glossary and concurrent locale isolation.

## API (not wired to app)
```python
from epw_climate_analyzer.i18n import get_locale, set_locale, tr
set_locale(session_state, "ru")
text = tr("nav.temperature", locale=get_locale(session_state))
finding = tr("finding.example.temperature_mean", locale="de", value=12.4, unit="°C")
```

All consumers, callbacks, fragments and report workers must pass locale explicitly. Never translate machine identifiers, stored option values, EPW fields, chart data, unit symbols or user-authored text. Catalog text is plain text, not trusted HTML; consumers must escape untrusted dynamic text for the relevant output context. No actual application text or rendering has changed.

## Maintenance
Add a stable key and typed fields to message_schema.json; add all four translations in catalogs; mark review status draft_review; add or update tests, review glossary and unit basis. English source wording must match the existing UI where migrated, with exceptions explicitly approved. Approval remains a future human review gate; this stage does not silently promote draft translations to approved. Further locale families and report chapters must migrate in vertical slices.

## Next
C: language selector, navigation and common UI/ About pilot; verify actual browser/session behaviour, exact English parity, provider and persistent compatibility. Decide reset/reload language preference and mixed-language report policy before wiring. Full report/plot translation, plural and typography review are future stages.
