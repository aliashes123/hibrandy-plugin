---
name: audit-report
description: Produce a Brandy audit or before-and-after report from supplied website evidence, crawl files, findings and prompt observations using native file tools.
---

Read [evidence rules](references/methodology.md), [host output limits](references/host-capabilities.md) and [the report format](assets/report-format.md). A report must be grounded in supplied or actually collected data; do not add synthetic results to fill gaps.

For supplied Google AI/Bing AI/inspection/Lighthouse/CrUX files, read [first-party evidence](references/first-party-evidence.md). Use technical-audit's offline parser when available; preserve source, period, coverage, unknowns and ecosystem-specific units. Keep imported impressions, citation counts, indexed status and lab/field metrics in separate panels.

Reconcile page counts, findings, metric denominators and observation times before writing. Keep observed defects, interpretations, experiment hypotheses and unavailable evidence distinguishable. Show coverage and method changes next to any comparison. Explain sitemap/indexability observations separately from actual indexing or consumer-search evidence.

Prepare a concise decision summary, traceable findings, prioritized actions, owner decisions and limitations. Use readable evidence tables and link to actual source URLs/files. Escape untrusted text in HTML and use self-contained local assets. Avoid remote fonts, analytics, image beacons or hosted rendering.

Write HTML, Markdown, CSV and JSON with the host's available file/code tools. If file tools are absent, deliver the complete report in chat. A PDF may use an existing host renderer or the user's browser Print to PDF; unavailable PDF tooling must not trigger an external service. Ask the owner to review factual conclusions and recommended priorities. No account, Brandy backend or paid API is involved.
