# R2.23 FINAL — technical production admission and baseline freeze

User-approved policy (2026-12-01): scientific/numerical stability, browser functionality, report/export parity and structural catalogue integrity remain blocking. Outstanding linguistic review is recorded, not silently approved. Subsequent observed translation defects are corrected through hotfixes.

## Reconciled sources

- Selector candidate: `3e01d590deadb15b37ccf7f097535905c8204772`, 19 successful complete workflows and four successful focused jobs. The old F-Q5 baseline polling job cannot complete on this SHA because the standalone solar-final workflow was not triggered.
- Solar final qualification: `c0cd65bee008ff2653676401e336809852f01394`, run 46670004367, job 142722314953. Reuse is restricted to the exact reviewed selector-only tree delta and exact release-controller/documentation delta. All other changes fail closed.
- The focused residual audit artifact 15502494369 is bound to the selector candidate and retained as evidence. Strict linguistic review remains distinct from production admission under the revised policy.
- Dedicated one-shot final controller does not repeat completed scientific calculations or wait for unscheduled workflows. It supersedes the obsolete polling gate for this release only; future hotfixes require new evidence and an appropriately scoped gate.
- The freeze job creates the non-force-pushed Git tag `climate-r223-final` only after admission. Do not move this tag. Retain the F-Q16 recovery point and selector SHA. Future hotfixes are separate commits/tags.
- Existing public publication and deployment authorization is unchanged. No merge to main or public deployment is performed by this workflow. The existing Streamlit deployment contract must be reconciled separately before changing its public-release setting. The tag is an immutable-by-policy recovery reference; it does not itself configure a hosted service.

## Recovery

Record the current deployed SHA and deployment settings before deployment. Restore the exact approved tagged tree through the normal deployment route, not a destructive history rewrite. A rollback to a prior version must also preserve compatible dependencies and deployment configuration.
