# R2.29 HF2 — native selector and compact dataset labels

HF1's real browser timed out on a getByText assertion for a native selected
value (Wien-Innere.Stadt, TMYx 2007-2021). The screenshot shows a selected,
clipped SRC-TMYx label; it does not establish that the server discarded the
selection. HF2 separates native input inspection from a server-rendered
canonical ID receipt and adds a real Streamlit AppTest widget callback check.

Labels derive the dataset family and explicit period from provider filenames;
for example TMYx · 2007–2021. No years are invented. Real label collisions get
stable suffixes; full canonical ID remains in a separate receipt and Find
Climate metadata. Compare's unrestricted list retains station identification.
A monotonically increasing registration generation rejects stale callbacks
even after returning to an earlier locale/option set. The exact ID remains
the authority for metadata and download.

Browser verification uses independently extracted rows from the reviewed
catalogue, actual option clicks, server receipt, native selected label,
four-language persistence, actual provider requests, activated/basket
filename and source URL. Existing R2.29 map/GeoSphere and HF1 security gates
remain mandatory. No deployment until results are reviewed.
