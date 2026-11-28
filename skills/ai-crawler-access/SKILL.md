---
name: ai-crawler-access
description: Review robots.txt, index directives and supplied network evidence for search-crawler access while distinguishing search discovery, training controls and user retrieval.
---

Read [crawler controls](references/crawler-controls.md), [collection modes](references/host-capabilities.md) and [evidence rules](references/methodology.md).

Use supplied control files or the host's own tools to inspect robots.txt and several valuable URL paths. Separate each provider agent's declared policy from actual HTTP evidence, rendered availability and indexing. Use per-origin robots rules; a www redirect does not make rules from a different origin authoritative. Record the applicable rule and observation date.

Check meta robots, X-Robots-Tag, canonical and visible bot challenges when those data exist. If the owner provides CDN/WAF exports or logs, inspect them for the named provider and verify identity using the provider's published approach. A generic successful request cannot prove provider access; a copied user agent cannot prove request identity.

Provide an access matrix with agent purpose, important path, declared policy, observed response and remaining uncertainty. Draft precise configuration changes for owner review, preserving the owner's training preference. Treat llms.txt as an optional experiment, never a mandatory fix. Do not change files or publish controls without a separate implementation request. No external crawler service, account or metered API is used.
