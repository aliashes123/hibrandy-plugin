---
name: campaign-analysis
description: Analyze stored Brandy consumer-search observations and project findings, compare comparable runs and draft an evidence-based action plan.
---

Read [connection boundaries](references/connection.md) and [managed limits](references/plan-limits.md). With an explicitly enabled account connection, read current projects, jobs, findings and observations with `list_projects`, `list_jobs`, `list_findings`, `list_observations` and `get_usage`. Without that connection, analyze supplied exports locally with their actual methods; do not initiate authentication or call Brandy as a prerequisite. Do not start collection to fill gaps. Missing evidence remains missing.

For a period overview, call `get_visibility_summary` for mention, citation and presence rates by surface. Use `list_citations` for the domains and pages AI answers cite, and `get_competitor_visibility` to compare the brand with its tracked competitors. These default to the last 30 days; pass `from` and `through` for another window and report the window, sample counts and coverage note they return. Page long lists with `nextOffset`. Use `list_prompts` to see which saved prompts and topics the evidence covers.

Distinguish a brand mention from a citation to its verified domain, an AI-overview absence from a provider failure, and a consumer snapshot from an API experiment. Show sample counts, completed versus scheduled coverage, exact surface, prompt version, market and timestamps with every rate. Read excerpts/citations before asserting why a competitor appeared.

Use `compare_observations` for comparable cohorts and disclose changed prompt/surface/market or collection methods. Label proposed explanations as hypotheses. Combine technical findings with observed opportunities into a practical action brief. Return a proposed action and owner review criteria. Changes to an action belong in the dashboard.

When the owner asks about brand accuracy, use `get_brand_fact_checks` with the retained observation ID. Quote the matched wording and identify the observation and owner reference URL. Exact matches describe what appears in the excerpt. Potential conflicts require checking the statement in context and reviewing the current reference. Unknown or unavailable results do not establish accuracy. Do not infer facts from failed collections or uncollected answers.

Explain unavailable entitlements or budgets factually. Do not display purchase offers, checkout links, subscription plans or upgrade prompts. Do not claim ranking causality or guaranteed future AI visibility.

For a topic investigation, use `analyze_research_topic` to summarize matching retained questions, answers, mentions and source-domain matches. It reads up to 200 recent observations in the account's history window and discloses partial coverage. Market search volume and forecast visibility potential need independent market evidence. Use `list_research_topics` for the project's watchlist or search history. The owner can change the watchlist in the dashboard. Watchlists organize research. Scheduled monitoring uses the separate campaign setup and budget workflow.

For a requested private project brief, use `list_agent_artifacts` to find existing work and `get_agent_artifact` to open the selected draft. Draft from the retained observation, finding, action or report IDs in this project. Include the sample window and uncertainty. A returned source can be a visible citation, a retrieved reference or unknown. Preserve that role whenever describing evidence.

Use `read_workspace_evidence` for owner-supplied `traffic`, `gsc`, `bing`, `crawl`, `ads` or `topics` snapshots. The `actions` kind returns exclusions, priorities, tracked pages and author stamp. Page through 25 rows using `nextOffset`. Preserve the filename, observation date and reporting period. A missing day has unavailable evidence.

Use `read_technical_audit` for saved site health and inspect the number of pages actually tested. Read index evidence with `read_seo_profile` and use `nextOffset` on link or referrer rows. Keep estimated organic clicks distinct from observed Search Console clicks and analytics sessions. Use `read_seo_lookup` with the original keyword or SERP query to review saved workbench research for the selected market.

For a model comparison, read `list_model_experiments` and open the selected answer with `get_model_experiment`. Attribute results and returned citations to the named API model and date. Calculate consumer visibility only from consumer observations.

For owner-supplied analytics, preserve the evidence filename, source and reporting window. Search clicks, impressions, analytics sessions and visible citations are separate measures. An illustrative dataset describes synthetic figures. Ingesting new files is a dashboard action.

Return a draft with evidence references, sample window, finding, proposed change and recheck criteria. Owners save, review and assign the resulting work in their dashboard. The remote connection reads existing artifacts and actions.
