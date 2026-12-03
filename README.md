# Brandy AI Visibility

Brandy helps marketing and SEO teams see how AI assistants mention and cite their brand, and turn that evidence into audits, content briefs and reports. Published by Brandilite. Website: https://hibrandy.com.

## What is included

Eleven skills. Eight run locally with no account: brand brief, technical audit, AI crawler access, content and structured data, search research, prompt lab, improvement brief and audit report. Three account workflows (campaign management, campaign analysis and campaign report) read a connected Brandy workspace and fall back to files you supply when no connection exists.

## What runs and what it fetches

- **Skills** are Markdown instructions. They use your assistant's own file, code and web tools under the permissions you grant.
- **Local audit tool.** `skills/technical-audit/scripts` contains `brandilite_audit`, a Python 3.11+ command-line tool that uses only the standard library. Nothing is installed. Its `crawl` command fetches only the public website you name: robots.txt, sitemaps and up to 100 pages by default (1,000 at most), on that one site, honouring robots.txt, with the user agent `BrandiliteAudit/0.1`. Its other commands (`analyze`, `report`, `compare`, `import-evidence`, `capabilities`) read local files only and make no network requests. Output is written to the folder you choose.
- **No telemetry, no hooks, no background processes, no API keys.** Local skills never contact Brandy services or paid data providers.
- **Account connection.** This plugin declares one remote MCP server, `https://hibrandy.com/mcp` (`.mcp.json`). Nothing connects until you choose to sign in: your assistant then opens a Brandy sign-in page (OAuth). Without an account the server's tools stay unavailable and the local skills work as normal. Read only by default (scope `campaigns:read`). On the Brandy approval page you can also tick **Also allow changes** (scope `campaigns:write`, brand owners and admins only). Your assistant can then add, pause or resume prompts, add or remove competitors, set the analysis schedule and start an analysis; before an analysis starts it shows the credits it uses and asks you to agree. Billing, plans and account settings stay in the Brandy dashboard.

## Data and privacy

Files you supply stay on your computer unless you send them to your assistant. When connected, the assistant receives the workspace data its tools return. Privacy policy: https://hibrandy.com/privacy. Terms: https://hibrandy.com/terms.

## Help

Docs: https://hibrandy.com/docs/assistants. Support: https://hibrandy.com/support or hello@brandilite.com. Connection steps: CLAUDE-CONNECT.md. User guide: USER-GUIDE.md.

Report fonts are not bundled; generated reports use system fonts. See LICENSE for terms of use.
