# Crawl controls are separate decisions

Evaluate robots.txt at each origin and URL path for the actual agent. Keep an agent-specific rule separate from an HTTP response and from a provider's indexing status. A user-agent header can be copied by anyone; it is not proof that a request came from a provider. Provider access may also depend on CDN/WAF rules and published IP ranges.

Classify OAI-SearchBot as OpenAI search discovery and GPTBot as training-related; ChatGPT-User represents user-directed retrieval. Anthropic distinguishes ClaudeBot (training collection), Claude-SearchBot (search) and Claude-User (user-directed retrieval). Perplexity distinguishes PerplexityBot and user-directed retrieval. Verify provider definitions against the official pages when making a change; retrieval agents may follow different robots behavior from crawlers.

Google-Extended is a separate product control and should not be described as the control for Google Search AI features. Evaluate Google Search eligibility with Googlebot accessibility, indexability and snippet controls. Do not advise opening training access as a mandatory SEO fix.

Google Search Console also has a Search generative AI Include/Exclude/Inherit control. A public crawl cannot verify this private setting: record owner verification required unless current supplied account evidence establishes it. See [Google's control documentation](https://support.google.com/webmasters/answer/16908024).

For each important URL, record robots availability, applicable group/rule, declared allowance, actual status or challenge, meta robots, X-Robots-Tag and canonical. Describe contradictions without pretending a generic request simulates the provider's network or browser. Inspect a user-supplied CDN rule/export if network-level proof is needed.

`llms.txt` may be recorded as an optional experiment. Its absence is not a defect or a prerequisite for inclusion in AI search. Do not award ranking points for its presence.

References: [OpenAI crawler definitions](https://developers.openai.com/api/docs/bots), [Anthropic crawler definitions](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler), [Perplexity crawler definitions](https://docs.perplexity.ai/docs/resources/perplexity-crawlers), [Google AI feature guidance](https://developers.google.com/search/docs/appearance/ai-features), [Google robots interpretation](https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt).
