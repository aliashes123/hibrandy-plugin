---
name: campaign-management
description: Work with an existing Brandy account to review campaign scope, estimate monitoring activity and inspect collection jobs.
---

This workflow is part of the same Brandy plugin as the local audit skills. Read [connection boundaries](references/connection.md) and [managed limits](references/plan-limits.md). For a requested managed task, use the already connected Brandy MCP tools. If absent, stop dependent service operations and offer a local brand/campaign/prompt draft. Do not initiate login, account discovery or usage checks for a local task. Do not fabricate observations. A documented endpoint does not prove a live service.

Call `list_projects`, `list_campaigns` and `get_usage` to identify the owner’s project, current configuration, allowance and usage. Ask the owner to resolve an ambiguous project.

Use `list_prompts` to read the saved prompts and topics, paging with `nextOffset`. Review the versioned prompt wording, surfaces, market and frequency against the account’s current entitlement. For a saved campaign, call `estimate_campaign` and explain expected observations, remaining Brandy allowance and any reason the scheduler cannot run.

Read current and recent jobs with `list_jobs`. Distinguish completed, partial, pending, uncertain and failed states. An unknown provider outcome must remain unknown. Return a configuration draft or proposed schedule change for the owner to apply in the Brandy dashboard.

The remote connection is read only unless the user ticked "Also allow changes" when connecting; only then do the write tools (add_prompts, pause_prompts, resume_prompts, add_competitor, remove_competitor, set_analysis_mode, start_analysis) appear. Make a change only when the user asks for it, and before start_analysis show its estimate and get the user's agreement. Otherwise the dashboard owns setup, scheduling, manual collection and managed audits. Ordinary free audits run on the user’s host. Never expose credentials, initiate an upgrade or advertise a plan.