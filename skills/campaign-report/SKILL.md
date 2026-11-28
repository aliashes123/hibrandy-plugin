---
name: campaign-report
description: Retrieve a private report or draft an evidence-based summary for an authorized Brandy project using completed stored observations and audits.
---

Read [connection boundaries](references/connection.md) and [managed limits](references/plan-limits.md). With an explicitly enabled account connection, identify the project using `list_projects` and inspect `list_reports`, `list_jobs`, `list_findings` and `list_observations`. Prefer an existing matching report. Without a connection, produce a local report from supplied evidence using [the report format](assets/report-format.md); do not initiate account discovery or authentication. Do not begin fresh collection to fill a report.

Use `download_report` for an existing, authorized report. Return the artifact without exposing an internal storage identifier or bearer token. If no matching report exists, draft a local summary from eligible retained evidence. The owner can generate a new private HTML, PDF or CSV artifact in the dashboard.

Keep completed, partial, failed and synthetic demo reports distinguishable. Include coverage, denominators, market, prompt versions, observation dates and evidence limitations. Interpret rates only over eligible completed observations. A partial PDF failure may be explained with an available HTML report; never invent a successful file.

Reports and scheduled delivery follow the account's authorized configuration. Do not email, publish or share externally without an explicit delivery request and recipient review. This skill has no checkout, plan promotion or upgrade behavior.
