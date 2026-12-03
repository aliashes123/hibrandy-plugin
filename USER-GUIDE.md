# Brandy user workflows

Install one plugin for your host. All eleven workflows are discoverable; existing account entitlements unlock the optional managed tools. The plugin has no account check, telemetry or provider credential. Local workflows use no Brandy service or API; your assistant and computer do the work.

## Start with a useful request

**Setting up Brandy in the private pilot.** Sign in, enter your website and choose **Generate Brand DNA**. An older saved draft offers **Generate from website** on the Brand DNA step. Brandy reads the public homepage and drafts an offer, audience, writing voice, research topics and questions. Check its source, edit the wording and select the questions you want to keep. **Open dashboard** saves your profile and selected prompts to your account. Monitoring starts paused. If the homepage cannot be read, you can retry, import saved HTML or complete the profile yourself. [Open the hosted setup](https://hibrandy.com/onboarding)

| Workflow | Example request | Result |
|---|---|---|
| Brand brief | Establish my audience, offers, facts and priorities | Reviewable brand/question brief |
| Technical audit | Audit these files, or crawl my approved public origin | Bounded findings, graph and coverage |
| Crawler access | Review robots and these important paths | Search/training/retrieval matrix |
| Content and schema | Improve this page using verified facts | Copy/schema drafts and acceptance checks |
| Search research | Map these customer questions to useful pages | Sourced intent/opportunity table |
| Prompt lab | Create neutral discovery/comparison prompts | Versioned library and observation sheet |
| Improvement brief | Prioritize these findings for implementation | Evidence-linked actions and dependencies |
| Audit report | Make a branded report from this evidence | Local HTML/Markdown/CSV/JSON; browser PDF |
| Campaign management | Estimate my reviewed account campaign | Estimate, remaining allowance and existing job status |
| Campaign analysis | Compare my retained observations | Mentions, domain citations and limits |
| Campaign report | Retrieve an existing project report | Private report or local supplied-evidence fallback |

### Review saved SEO research from Codex or Claude

With the optional connection enabled, ask “For my workspace, what caused the technical health score to drop?” Brandy can read the latest saved crawl, show its coverage and identify affected URLs. A comparison requires an earlier audit supplied as evidence.

For backlink research, try “Which referring domains appear in my saved SEO profile? Show their authority and spam scores where available.” For workbench research, give the original term, for example “Open the saved keyword lookup for gym membership options.” For API experiments, ask “Show my latest model experiments and open the answer with its citations.” Each request reads saved evidence. Running a new lookup or experiment happens in the dashboard.

The assistant asks for business facts/priority review where needed. Drafts do not publish changes. No missing result is replaced with demonstration data. Configuring a connection does not authorize a run, recurring schedule or external delivery.

## Use a skill from Brandy

**Using the redesigned agent in the local review build.** Open **Agent**, then **Model**. OpenAI and Claude each show four choices. **Workspace** reads saved evidence or prepares a handoff to your own assistant. A synthetic preview never sends a question to a paid model. In a live workspace, the picker shows the remaining chat allowance; unavailable models cannot be selected.

To ask about a visual, use the **+** menu and inspect the preview before sending. Brandy sends one resized image to the selected managed model. For a video, it sends three frames sampled at 10%, 50% and 90%; it cannot hear the audio or see events between those frames. The original file stays on your device. The microphone dictates into the draft when your browser supports it; your browser may use its speech service. Review the text and press **Send** yourself.

Open **Settings → Skills → Plugin**. Open a local workflow, add your target or notes, then choose **Download local task**. Open that Markdown file and the relevant source files with the installed plugin in Codex or Claude Code. For workspace workflows select **Open in Agent** and review the question before sending. The agent analyzes available evidence within your account’s limits.

## Use the bundled local CLI

The `technical-audit/scripts` folder contains the standard-library `brandilite_audit` package and wrapper. With an existing Python 3.11+ interpreter, run from that folder:

```powershell
python -m brandilite_audit capabilities
python -m brandilite_audit crawl https://your-public-brand.example/ --max-pages 100 --output "audit output"
python -m brandilite_audit analyze --input "supplied HTML" --base-url https://your-public-brand.example/ --robots robots.txt --sitemap sitemap.xml --output "offline audit"
python -m brandilite_audit report --input "offline audit/audit.json" --output "offline audit"
python -m brandilite_audit compare --before "baseline/audit.json" --after "recheck/audit.json" --output comparison
```

Replace the synthetic `.example` origin with the actual authorized public origin for a live crawl. The crawler stays on one exact origin, respects robots/path restrictions and refuses private/operator/paid-provider hosts. Default 100 attempted pages, maximum 1,000. Source HTML only; no JavaScript engine or indexing confirmation. Offline commands make no requests. If the host has no Python or network tools, use supplied files or a clearly labeled browser sample instead.

## Import evidence locally

```powershell
python -m brandilite_audit import-evidence --kind gsc-ai --input "Google AI Pages.csv" --property https://your-public-brand.example/ --start 2026-10-01 --end 2026-10-31 --aggregation "page table" --output "Google AI evidence"
python -m brandilite_audit import-evidence --kind bing-ai --input "Bing AI.csv" --output "Bing evidence"
python -m brandilite_audit import-evidence --kind url-inspection --input inspection.json --output "index evidence"
python -m brandilite_audit import-evidence --kind lighthouse --input lighthouse.json --output "lab evidence"
python -m brandilite_audit import-evidence --kind crux --input crux.json --output "field evidence"
python -m brandilite_audit import-evidence --kind keyword-research --input keywords.csv --source-label "Owner search export" --output "keyword evidence"
python -m brandilite_audit import-evidence --kind backlinks --input backlinks.csv --source-label "Owner link sample" --output "backlink evidence"
python -m brandilite_audit analyze --input "supplied HTML" --evidence "Google AI evidence/evidence.json" --evidence "Bing evidence/evidence.json" --output combined
```

Each import writes `evidence.json`, `evidence.csv` and self-contained reports. Files are limited to 10 MiB and 50,000 CSV rows. Keyword and backlink samples are limited to 2,000 rows. Use English CSV headers. Preserve original files for the source name, hash and owner-supplied metadata. Inspect coverage before reporting a conclusion.

| Kind | Accepted evidence | Meaning |
|---|---|---|
| gsc-ai | Dedicated Google AI report CSV: impressions plus pages/countries/devices/dates | Combined AI-feature impressions, not prompts/clicks or an AIO/AI Mode split. Generic Web exports remain separate under `analyze --gsc`. Export zeros may represent unavailable values. |
| bing-ai | AI Performance CSV: grounding queries/pages/dates and citations/cited pages/share | Sampled Microsoft ecosystem evidence; grounding queries differ from user prompts. Share is query-specific; no competitor domains inferred. |
| url-inspection | Google `inspectionResult.indexStatusResult` JSON | Indexed-version evidence; no live test or indexing submission. |
| lighthouse | Lighthouse JSON or PSI response with `lighthouseResult` | Lab diagnostics, not real-user CWV or AI visibility. |
| crux | `queryRecord` JSON with metrics and page/origin key | Field percentiles for the recorded window; missing records are unavailable, not failures. |
| keyword-research | CSV with `keyword` and one or more of `monthly_searches`, `ads_competition`, `ads_competition_index`, `keyword_difficulty`. Optional `market`, `language`. | Search estimates preserve ranges. Paid competition and organic difficulty remain separate. |
| backlinks | CSV with `source_url`, and optional `target_url`, `anchor_text`, `rel`, `first_seen`, `last_seen`. | Sample counts cover supplied source hosts and known source-target pairs. Source-only rows retain an unavailable target. |

These parsers do not connect to Google/Bing accounts or implement their AI-report APIs. A user-authorized host connector can supply files separately. Public crawling cannot verify Google's private Search generative AI inclusion setting. Missing llms.txt is optional; truthful schema and crawlability do not guarantee rankings or citations.

Normalize a copy of your research export to the documented headers. Use `100-1000` for a monthly search range and `YYYY-MM-DD` for link dates. Use `--source-label` to record the collection method. Research imports and reports run locally. Live keyword and backlink acquisition are outside the hosted pilot.

## Optional managed features

The optional MCP connection is read only by default (`campaigns:read`): use it to inspect campaigns, estimates, jobs, evidence and existing reports. If you tick **Also allow changes** when connecting (`campaigns:write`, owners and admins only), the assistant can also add, pause or resume prompts, add or remove competitors, set the analysis schedule and start an analysis after showing the credits and asking you to agree. Billing, plans, imports and new managed reports stay in the signed-in dashboard.

Open your workspace to review its available features and current usage. Local audit skills run on your computer without an account.

To check brand wording, open **Settings → Brand reference facts**. Save up to five full statements that name your brand, the owner reference URL for each, and any specific conflicting wording you want to flag. **Overview** compares exact statements in each retained answer excerpt. Managed reports sample up to 40 recent retained excerpts against the references current when the report is generated. A possible conflict calls for owner review. Unmatched wording stays unknown and failed or missing evidence stays unavailable.

The managed service is a separately configured deployment. Production OAuth, billing, provider fidelity and report delivery require live validation before launch. Account/payment management belongs in the website, not a plugin tool or chat flow. See [Codex connection](CODEX-CONNECT.md) or [Claude Code connection](CLAUDE-CONNECT.md). Strict local-only use leaves the connection disabled. Current setup steps for every assistant: https://hibrandy.com/docs/assistants
