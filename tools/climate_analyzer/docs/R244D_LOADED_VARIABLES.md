# R2.44D — Unified Loaded Variable Selection, Overlay UX & EPW/Measured Parity

Baseline: main 7ef4131cb0b9d86e759bf96e794a3c6dbc558016.

- One shared Overlay selector with source-first defaults, physical ordering,
  localized names, units and native statistic/code. The compact expandable
  inventory contains metadata only. Series rows are the only editing authority.
- Identical physical aliases at the same fixed cadence and coordinates share
  the loaded source selector if normalized values match exactly, including gaps.
  Independent reference identities and different values/cadences remain distinct.
  Native keeps reference labels; existing canonical physical aggregation can
  be selected only for an exact alias of an already-prepared physical frame.
  Calendar/reference-only quantities stay native-locked.
- Preserve independent series styling, up to six physical series, native export,
  global measured filters and existing chart engines. Display mode admits
  panels automatically for categorical records or more than two units.
- Shared metadata inventory in measured domain explorers; unchanged domain
  chart and variable keys. No parallel active selector or new provider tabs.
- Qualification retains all R2.44C gates, adds exact alias/non-alias tests,
  four-language inventory and real Streamlit mixed and three-unit controls.
