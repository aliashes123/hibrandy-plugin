# Select a collection mode

Free execution uses only the user's host/computer and supplied files. It must not create an account, contact a Brandy service, send telemetry, call a metered data/LLM service, or invoke a hosted report renderer. Do not install packages automatically or assume a third-party connector is free. A host subscription and its usage limits are separate from this toolkit.

1. Inspect available code, file and native browsing tools. If a Python interpreter and direct public HTTP networking are permitted, the technical-audit skill can run its bundled standard-library crawler. Keep the crawl bounded; default to 100 pages on one canonical origin.
2. If code or HTTP networking is unavailable, use the host's already available browser/fetch tool for a clearly labelled sample. Browser text does not establish HTTP headers, raw HTML, complete link graphs or index status.
3. If browsing cannot supply the needed evidence, use supplied HTML, robots.txt, sitemap XML, JSON-LD, crawl exports or Search Console CSV. Offline file processing needs no network. Explain exactly which checks remain unavailable.
4. Produce a structured report in chat. Write HTML, CSV, JSON or Markdown with native file/code tools when available. PDF requires an existing host renderer or the user's browser Print to PDF; never call an external renderer as a fallback.

Codex/Claude Code can run packaged scripts subject to their runtime/network permissions. ChatGPT Work networking is configurable. Ordinary ChatGPT chat does not guarantee a crawler runtime. Claude chat mounts a skill's own scripts in its sandbox, but arbitrary-domain networking depends on effective settings. Never claim the presence of a skill grants an execution capability.

Host references: [OpenAI skill resources](https://developers.openai.com/plugins/build/skills), [Work networking](https://learn.chatgpt.com/docs/enterprise/chatgpt-work-overview), [Claude scripts](https://claude.com/docs/skills/how-to#add-scripts), [Claude network access](https://support.claude.com/en/articles/12111783-create-and-edit-files-with-claude).
