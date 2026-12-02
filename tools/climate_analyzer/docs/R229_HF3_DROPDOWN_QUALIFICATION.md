# R2.29 HF3 — native dropdown interaction and download evidence

HF2 evidence (run 46897958671, artifact 15615022212) confirms initial compact
label TMYx · 2004–2018 and canonical receipt for Wien-Innere.Stadt. The browser
timed out waiting for an option popup after a combobox click. AppTest's real
Streamlit state transition passed; the browser failure alone does not establish
a production state-loss defect. HF3 therefore preserves the HF2 canonical
selection module and compact labels.

Browser recovery waits for a quiet application, avoids a redundant click on
an already selected station, opens the visible native control, and uses
accessible combobox/keyboard alternatives if needed. No synthetic widget
events, forced clicks, direct session-state changes or skipped download gates.
The popup must expose two or more real options. Selection is checked against
the independently read catalogue and server receipt. Record DOM contract,
native option opening, each locale transition and download evidence even
when a later gate fails. Both actual provider-download routes remain mandatory.

Correct the collision fixture to assert both intentional suffixes and the
unsuffixed two-row case. Run both Python matrix jobs even if one fails.
Add original requested URL to the existing final-URL provenance so redirects
do not cause ambiguous evidence. Verify original selected URL, final
approved-provider URL and the actual activated/basket filename separately.
All original HTTPS/host, redirect, payload and archive checks remain intact.
No change to R2.28, R2.30 or the physical-station map algorithm.
