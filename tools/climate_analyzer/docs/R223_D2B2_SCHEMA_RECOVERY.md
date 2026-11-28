# D2B2 — Scientific catalog recovery

D2B1 failed at strict catalog validation before browser startup. The schema extraction regex omitted digits in placeholder identifiers. All four scientific catalogs were checked for identical named placeholders. Corrected keys: finding.temperature.duration, finding.temperature.distribution. The strict validator is unchanged. No production code, runtime or scientific equations changed in this recovery commit. CI remains required.
