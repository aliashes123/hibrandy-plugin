# Technical audit and discovery

Start with the submitted origin, its final redirect destination and the requested page scope. Respect crawl exclusions and robots policy. Use bounded public HTTP GET requests, per-origin pacing, timeouts, redirect and response-byte limits. Reject local/private targets and do not submit forms or follow faceted calendars, infinite pagination or logout links. Do not silently expand into other subdomains.

Combine sitemap URLs and HTML links to build the discovered inventory. Follow nested indexes within the file, byte and depth limits. Compare sampled entries against HTTP status, canonical, noindex and robots evidence. If only a sitemap exposed a page, say “no incoming link found within this crawl” and include the crawl scope.

Read each page's `parsed.entityChecks` for Organization, Person and ContactPoint declarations in source JSON-LD. The local vocabulary includes Schema.org 29.3 subclasses such as HealthClub. Brandy checks for an organization name and URL or identifier, a person's name, and a contact purpose with a channel. Suggest applicable fields using facts visible on the page. Match identifiers within each document. Mark malformed, bounded or unsupported context evidence as partial. Older exports retain the JSON-LD blocks and Brandy's web import can inspect them locally. Microdata, RDFa and JavaScript-injected markup require separate evidence.

[Organization](https://schema.org/Organization) · [Person](https://schema.org/Person) · [ContactPoint](https://schema.org/ContactPoint) · [Google organization markup guidance](https://developers.google.com/search/docs/appearance/structured-data/organization)

Check status/redirect chains, index directives, canonical consistency, title/description duplicates, meaningful headings, language, links and JSON-LD syntax. Report broken internal links only after actually checking the target. Missing descriptions, multiple H1s or a schema type are context-dependent observations, not automatic severe defects. A render-dependent site requires a distinct rendered observation; an empty source body is evidence of a limitation.

Prioritize reproducible access/index-control defects on valuable pages before template-level refinements. Compare two runs with the same scope/rule versions and distinguish fixed, persistent, new and no-longer-observed findings. A changed result after a site edit establishes observed behavior, not causal ranking improvement.

References: [Sitemap guidance](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap), [Canonical guidance](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls), [Robots meta controls](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag).
