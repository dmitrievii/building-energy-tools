# R2.44F — Compact measured request and isolated variable draft

- Provider codes and methodological captions are moved to one closed technical-details popover; per-variable evidence remains in the selection tooltip. Only partial/outside availability is shown directly; outside admission and optional QC remain unchanged.
- Variable selection, flags, search and pagination run in a Streamlit fragment. The actual download button stays outside and revalidates the current canonical selection on full rerun. Provider resolution, date, station and language changes still execute the parent.
- Real browser qualification asserts unchanged main-run counter during search/checkbox actions. Provider smoke validates the exact collection-qualified request key, not visible diagnostic prose. No change to physical or quality admission.
