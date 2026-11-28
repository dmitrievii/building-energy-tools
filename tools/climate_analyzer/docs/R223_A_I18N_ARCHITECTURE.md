# R2.23 A — Internationalization architecture and migration contract

## Frozen reference and scope
- R2.22 FINAL: `480998b349834311531a5271ff64f1ccf7c468b2`, source tree `d125db94f53568818e3214048cdcfe9fe8dabf46`.
- Archive: `archive/climate-r222-final`; never develop on it.
- Development: `climate-r223-i18n`; no merge/deployment in stage A.
- Baseline qualification: 12/12 workflows, 78/78 lifecycle cycles, 27/27 scientific parity observations; post-merge live browser audit passed.
- Stage A is evidence and design only. No scientific, runtime, application UI or dependency changes.

## Source inventory
192 Python source files (app.py + 191 package files), 2,874,771 bytes. app.py: 6,802 lines, 363,649 bytes. The baseline contains 197 Python test files. The adjacent JSON manifest records all baseline source blob SHAs, sizes and preliminary review groups. The scanner inventories Python literal and formatted-string occurrences using the AST, with source locations and conservative review categories; it is not a list of approved translation messages. It intentionally retains ambiguous English-valued identifiers, keys and docstrings. Run from the Climate Analyzer directory:

```sh
python -m unittest discover -s tests -p test_i18n_inventory.py -v
python scripts/i18n_inventory.py --output artifacts/i18n/r223-string-inventory.json
```

A branch-only workflow produces the full candidate inventory as a downloadable artifact. Non-Python templates, HTML/JS/CSS strings, chart-generated text, provider metadata, generated content, static assets and third-party Streamlit/Plotly controls require additional surface review. Do not equate candidate counts to unique translation keys.

## Architecture decision: presentation-boundary translation
Use Python standard library plus UTF-8 JSON catalogs keyed by stable semantic message IDs. No machine-translation request in the live application, no global gettext install, no monkeypatch of Streamlit, no process-wide locale change, no translator that retains session frames. Define en as the canonical source catalog. Use de, es, ru as explicitly reviewed catalogs. Keep catalogs immutable after loading; keep selected locale as a small session-owned scalar. Future code should take explicit locale parameters through renderers/exports, including callbacks, fragments, atlas/report worker processes. Missing-key fallback to English may support development, but production admission requires complete reviewed coverage for the enabled surface and clear diagnostics. Unknown keys and format-field mismatches fail tests.

Example conceptual API (not implemented in A): tr("nav.temperature", locale=locale); tr("finding.temperature.range", locale=locale, minimum=..., maximum=..., unit=...). Complete grammatical messages, named typed parameters, explicit plural categories (especially Russian), no concatenated sentence fragments or translation by source-text replacement. Catalog namespaces: nav, source, common, controls, quantity, chart, category, finding, report, export, diagnostic, about. Separate translated display of numbers/dates from canonical ISO data, physical units, numeric arrays, time indexes, and export machine schemas. Preserve source titles, station names, URLs, product names and user-entered chart overrides unless specifically localized. Default English must reproduce existing text exactly during migration.

## Semantic identity before localization
Existing navigation, dispatch, analysis options, chart kind, quantity name, source mode, cache key, report identity and widget state may contain English strings. Keep existing canonical values during first migration, localize display through format_func or explicit presentation adapters. Do not translate strings used in comparisons or state transitions. Stable widget keys for every migrated control; confirm state survives language changes, callback/rerender paths and source changes. Review chart type dispatch (including legacy wrappers), page keys and provider mode checks before extracting any value. English page IDs may remain canonical legacy IDs; a future ID migration is a separate qualified operation.

## Chart and scientific narrative contract
Keep calculations and numeric arrays locale-neutral. Translate only explicit presentation fields (title, axis labels, legend labels, hover labels, categorical display labels, annotations). Do not bulk replace strings in Plotly JSON: axis/category ordering, trace IDs, legend grouping, customdata, metadata and user override semantics may be scientific or operational. Preserve category IDs and order; use translated tick labels or explicitly mapped display fields. Shared chart label/quantity glossary with unit conventions and review.
- Preserve the quantity-first interpretation dispatch in profile_interpretation.py and all domain findings modules.
- One chart, one interpretation per selected locale; generate once, bind the final text, save the exact localized figure and narrative. Existing figure_interpretation_contract.py hashes must continue validating; never retranslate saved text separately for PDF or HTML.
- Initial report language policy (proposed): saved diagrams keep capture language. Warn before exporting a mixed-language report; an explicit future regeneration action can create a coherent new-language report, never silently modify existing snapshots. Legacy records without locale are English.
- Report/atlas background workers receive locale explicitly; no shared mutable translation context. Qualify UTF-8, Cyrillic font embedding, chart static exports, PDF/HTML escaping, pagination, long German labels and ES/RU grammatical agreement. Keep machine-readable CSV/EPW/JSON schemas stable.

## Selective modularization, not rewrite
app.py currently owns lazy dependency loading, main routing, renderers, source bindings, callback/fragment functions and state handoff. source_parity_runtime.py installs wrappers into app globals and persistent_app_runtime.py loads a stable app namespace. Moving functions blindly risks bypassing monkeypatched dependencies or changing closure ownership. Preserve main, _execute_page, _render_page_shell, legacy symbol names, runtime composition order, caching and lifecycle semantics until dependency boundaries are explicitly tested.
1. Add independent i18n core/catalog validation and glossary outside app.py.
2. Migrate existing UI modules (sidebar_layout, ui_contract, about_content, release_info), using canonical keys.
3. Extract small pure presentation helpers, not source/routing/runtime ownership. Start with one vertical slice, Temperature, including chart presentation and report round-trip. Keep compatibility facades for functions accessed by legacy source adapters.
4. Migrate climate families and existing UI modules incrementally. Split a page module only after verifying all call sites, wrapper bindings and callback/fragment dependencies; use explicit dependencies, not import app.py or shared global mutation.
5. Keep calculation modules unchanged unless a proven display/semantic coupling requires a narrowly qualified adapter.

## Migration and release gates
| Stage | Scope | Admission |
|---|---|---|
| A | Inventory, architecture, baseline | AST scanner tests and review evidence |
| B | Locale core, catalog schema, fallback, glossary and tests | No UI changes; deterministic formatting, placeholder/plural checks, session isolation |
| C | Language selector, navigation, common UI and About | English exact parity; stable state/widget IDs; EN/DE/ES/RU browser smoke |
| D | Temperature vertical slice incl. chart labels and interpretation | Numeric parity; per-locale exact capture/export; provider path and Degree days fragment |
| E | Humidity, wind, radiation, sky, precipitation, comfort, shading, design | One qualified family at a time; consistent glossary and category order |
| F | Comparison, source/provider workflows, reports, PDF/HTML/atlas | Locale isolation incl. workers; multilingual typography, mixed-language policy |
| G | Translation review, full application and production qualification | Complete enabled-surface coverage, full scientific and memory regression, browser and live deployment |

English remains canonical. Preserve existing exact scientific fingerprints for English; add language-neutral arrays and semantic metadata parity for cross-locale comparisons, with explicit localized field allowlists. Do not weaken existing exact callback/snapshot checks: within each locale the displayed and saved graph+interpretation must be exact. Test concurrent sessions using different languages, language switch with active EPW/report and filters, cache ownership, reset/reload, no retained EPW or AppSessions, 64 MiB warm drift, native and persistent runtime arms. Preserve prior source qualifications and inspect all browser selectors before changing labels. No default locale preference in process-global variables. No production merge until complete qualified release, unless a separately approved English-only infrastructure release passes gates.

## Catalog maintenance
English catalog is source of truth; stable message IDs and translator context, source revision/hash, placeholders, units, plural forms and glossary references. Catalog validator rejects invalid placeholders and unauthorized markup; review statuses tracked separately from runtime strings. Add/change English first, mark other languages stale, review technical terminology before release. Human scientific review required for all three translations. Translation coverage is measured against reachable message keys, not raw string counts. Avoid silent fallback for a supposedly complete language. Preserve old saved snapshots and canonical file schemas. No new dependency required in stages A/B.

## Explicit open decisions
- Confirm locale selector placement and whether initial preference is English or browser locale (recommend English until user selects another language).
- Confirm mixed-language report workflow before F.
- Actual translated terminology and decimal/date format policy need scientific/editorial review; no translation is approved here.
- Full inventory candidate classifications need manual adjudication. Source manifest names are not a proof of all visible text.
