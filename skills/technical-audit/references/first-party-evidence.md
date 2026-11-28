# Owner-supplied first-party evidence

Use technical-audit's packaged local CLI for deterministic imports; never log into a provider, call Brandy or use paid APIs as an import prerequisite.

`import-evidence --kind KIND --input FILE --output DIR [--property URL] [--start YYYY-MM-DD] [--end YYYY-MM-DD] [--timezone ZONE] [--aggregation DESCRIPTION]`

- `gsc-ai`: English dedicated Google generative AI CSV with impressions and page/country/device/date dimension. Generic Web exports containing clicks/queries/CTR/position are rejected. No original prompts, clicks, separate AI Mode/AIO results or API integration are inferred. Unknown values stay unknown; zeros are flagged because unavailable UI values can become zero in exports.
- `bing-ai`: English AI Performance CSV with grounding query/page/date and citations, cited pages, average cited pages or citation share. Preserve sampling, query-specific percentages and Microsoft ecosystem scope. Grounding queries are not necessarily user prompts; citation share does not reveal competitor domains or rankings.
- `url-inspection`: Google `inspectionResult.indexStatusResult` JSON; indexed-version evidence, not a live test or an indexing request.
- `lighthouse`: Lighthouse JSON or PSI `lighthouseResult`; lab diagnostics under supplied settings, not real-user CWV or AI visibility.
- `crux`: `queryRecord` JSON; page/origin field percentiles and collection period. A 404/no-record response is unavailable, never poor performance.

Output includes `evidence.json`, `evidence.csv` and branded local reports. Attach normalized evidence using repeatable `analyze --evidence FILE`. Inputs are limited to 10 MiB and 50,000 CSV rows. Unsupported/localized columns require review. Preserve the original export separately; property, filters, aggregation and dates are owner supplied, not independently authenticated.

No Google/Bing account connection or AI-report API is implemented by this parser. Existing host-authorized connectors are separate. Google Search Console's Search generative AI Include/Exclude/Inherit setting needs owner evidence; a public crawl cannot observe it.

Official contracts: [Google AI report](https://support.google.com/webmasters/answer/16984139), [Google inspection](https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect), [Bing AI report](https://www.bing.com/webmasters/help/ai-performance-9f8e7d6c), [Lighthouse](https://developer.chrome.com/docs/lighthouse/overview), [CrUX](https://developer.chrome.com/docs/crux/api), [Google AI inclusion setting](https://support.google.com/webmasters/answer/16908024).
