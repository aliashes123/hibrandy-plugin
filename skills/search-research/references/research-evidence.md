# Keyword and backlink research

Use the `import-evidence` command in technical-audit, or work directly from a small supplied table when the host cannot run Python. Keep the original export and record source, market, language, period, filters and what rows were supplied. The plugin reads local files without contacting providers. Account setup and data acquisition have their own terms and costs.

## Keywords

Use an English UTF-8 CSV with `keyword` and at least one named metric column. Rename columns in a copy of the export using the following mapping.

| Column | What to supply |
|---|---|
| `monthly_searches` | Source estimate per month as a whole number or a range such as `100-1000`. |
| `ads_competition` | Low, medium or high advertising competition from your source. |
| `ads_competition_index` | Source's advertising competition on a 0–100 scale. |
| `keyword_difficulty` | Source's organic difficulty metric on a 0–100 scale. |
| `market`, `language` | Reported market and language, when available. |

Google Keyword Planner's average monthly searches and Competition columns can be mapped to `monthly_searches` and `ads_competition`. Its Competition column measures advertiser activity. Organic keyword difficulty is a separate estimate provided by some research tools. Preserve blanks, ranges and zeros separately. Keep competitor, market and provider differences visible. Use Search Console impressions for observed traffic context on the supplied property, and retain their original unit.

## Backlinks

Use `source_url` for each supplied linking page. Optional fields are `target_url`, `anchor_text`, `rel`, `first_seen` and `last_seen`. Dates use `YYYY-MM-DD`. A Search Console source-only export leaves target blank. If a manually inspected source shows an actual link, record the source URL, target URL and observation date. A third-party mention or AI answer citation alone supplies no backlink observation.

Review source relevance and the content a link points to. Count exact supplied source-target pairs separately from distinct source hosts. A blank attribute supplies no follow status. Treat rows as a sampled link profile from the supplied period. A source-only row does not establish a target, and uncrawled sources remain unverified.

## Local command

```text
import-evidence --kind keyword-research --input keywords.csv --source-label "Owner export" --output keyword-report
import-evidence --kind backlinks --input backlinks.csv --source-label "Owner link sample" --output backlink-report
```

Each input accepts up to 2,000 rows and 10 MiB. Each command writes normalized evidence, a formula-safe CSV and local reports. Attach `evidence.json` to an audit with repeatable `analyze --evidence` arguments.

Saved supported research exports retain their original attribution and scope. Keep source documents with the audit.
