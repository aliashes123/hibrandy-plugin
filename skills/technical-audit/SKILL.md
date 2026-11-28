---
name: technical-audit
description: Audit technical SEO with a bounded local crawl or supplied files; import Google AI/Bing AI CSV, URL Inspection, Lighthouse and CrUX JSON with honest coverage.
---

Read [collection modes](references/host-capabilities.md), [technical method](references/technical-method.md) and [evidence rules](references/methodology.md). Use the packaged [Python entrypoint](scripts/brandilite-audit.py) only after confirming an available interpreter and permitted file/network tools. It uses the standard library; do not install dependencies.

Run the entrypoint's `capabilities` command first. Invoke its absolute path using an available Python interpreter; in Claude Code/Cowork the skill directory is `${CLAUDE_SKILL_DIR}`, and in chat use the mounted skill folder. Arguments are separate values, never a shell-built URL string.

- `crawl URL --output DIR --max-pages 100` collects a bounded origin-scoped live sample. Honor host network restrictions and the crawler's safety errors. Never fall back to an external proxy, hosted crawler or paid API.
- `analyze --input PATH --output DIR` analyzes offline HTML, an existing audit or a folder. Supply `--base-url URL`, `--robots FILE`, repeated `--sitemap FILE`, `--gsc FILE` and `--brand NAME` only when those inputs are actually available.
- `report --input PATH --output DIR --format all` writes offline artifacts from an audit JSON file.
- `compare --before PATH --after PATH --output DIR` compares two stored audits. Keep scope and method differences visible.
- `import-evidence --kind KIND --input FILE --output DIR` parses supplied Google AI/Bing AI CSV or URL Inspection/Lighthouse/CrUX JSON. Read [first-party evidence](references/first-party-evidence.md) for accepted shapes, metadata and measurement boundaries. Attach its `evidence.json` using repeatable `analyze --evidence FILE`.

If execution or networking is unavailable, inspect a named sample with the host's native browser/fetch tools or supplied exports. Mark raw headers, link completeness and other unavailable evidence accordingly. Do not claim a full crawl from browser text.

Review `audit.json` findings and coverage against [the audit evidence contract](assets/audit.schema.json), then deliver the important observed defects, source URLs/files, remedies and verification steps. Explain sitemap membership versus index status. Keep content judgments separate from deterministic defects. Generate a report with existing host tools; HTML can be printed to PDF by the user. No Brandy endpoint, account, telemetry or paid-provider call is part of this workflow.
