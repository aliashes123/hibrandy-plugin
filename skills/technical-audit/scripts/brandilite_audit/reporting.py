"""Self-contained escaped reports and comparable audit changes."""

import csv
import base64
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit

from .audit import save_audit, utc_now


DISCLAIMER = (
    "This audit checks supplied or locally retrieved source evidence. It does not measure AI answer visibility, "
    "confirm search-engine indexing, predict ranking gains, or produce an engine E-E-A-T score. "
    "llms.txt and special AI schema are not prerequisites for Google AI features. "
    "Observations, interpretations, hypotheses and unavailable evidence are labeled separately."
)
REFERENCES = [
    ("Google AI features", "https://developers.google.com/search/docs/appearance/ai-features"),
    ("OpenAI crawler purposes", "https://developers.openai.com/api/docs/bots"),
    ("Anthropic crawler purposes", "https://privacy.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler"),
    ("Perplexity crawler purposes", "https://docs.perplexity.ai/docs/resources/perplexity-crawlers"),
]


def _safe_link(url):
    try:
        parts = urlsplit(url)
        return parts.scheme in ("http", "https") and bool(parts.hostname) and not parts.username and not parts.password
    except ValueError:
        return False


def _html_link(url, label=None):
    safe_label = escape(label or url)
    return f'<a href="{escape(url, quote=True)}" rel="noreferrer noopener">{safe_label}</a>' if _safe_link(url) else safe_label


def _md(value):
    # Escape raw HTML and table/control characters in untrusted page content.
    value = escape(str(value)).replace("\n", " ").replace("\r", " ")
    for char in ("\\", "`", "*", "_", "[", "]", "(", ")", "!", "#", "|", ">"):
        value = value.replace(char, "\\" + char)
    return value


def _csv_cell(value):
    value = str(value)
    if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def markdown(audit):
    lines = ["# Brandilite Audit", ""]
    if audit["synthetic"]:
        lines.extend(["**SYNTHETIC DEMONSTRATION — invented brands and fixture evidence.**", ""])
    lines.extend([f"Domain: {_md(audit['baseUrl'])}", f"Observed: {_md(audit['observedAt'])}",
                  f"Method: {_md(audit['method'])} / {_md(audit['methodVersion'])}",
                  f"Coverage: {_md(audit['coverage']['status'])}; {len(audit['pages'])} pages; {len(audit['findings'])} findings.",
                  "", DISCLAIMER, "", "## Prioritized findings", "",
                  "| Priority | Finding | Evidence class | URL | Action |", "|---|---|---|---|---|"])
    for finding in audit["findings"]:
        lines.append("| " + " | ".join(_md(finding[field]) for field in ("severity", "title", "classification", "url", "remedy")) + " |")
    if not audit["findings"]:
        lines.append("| info | No configured issues found in collected evidence | interpretation | | This is not an all-clear for the whole site |")
    lines.extend(["", "## Coverage and limitations", ""])
    for limitation in audit["coverage"].get("limitations", []):
        lines.append("- " + _md(limitation))
    lines.append(f"- {len(audit['errors'])} collection errors; {len(audit['skipped'])} excluded URLs. See the JSON appendix.")
    lines.extend(["", "## Evidence appendix", ""])
    for item in audit["evidence"]:
        lines.extend([f"### {_md(item['id'])}", "", f"Kind: {_md(item['kind'])}; URL: {_md(item['url'])}",
                      "", "```json", json.dumps(item["value"], ensure_ascii=False, indent=2).replace("`", "\\u0060").replace("<", "\\u003c"), "```", ""])
    if audit.get("gsc"):
        lines.extend(["## Imported Search Console data", "", f"{audit['gsc']['rowCount']} supplied CSV rows; generic Web traffic cannot isolate Google AI features.", ""])
    for dataset in audit.get("externalEvidence", []):
        lines.extend(["## " + _md(dataset["label"]), "", "Owner-supplied file, not independently verified.", "", "```json",
                      json.dumps({"source": dataset["source"], "metadata": dataset["metadata"], "coverage": dataset["coverage"], "rowsPreview": dataset["rows"][:50]}, ensure_ascii=False, indent=2).replace("`", "\\u0060").replace("<", "\\u003c"), "```", ""])
    lines.extend(["## Method references", "", "Official rule references last checked 2026-11-15; platform policies can change.", ""])
    lines.extend(f"- [{label}]({url})" for label, url in REFERENCES)
    return "\n".join(lines) + "\n"


def _bar_chart(chart_id, title, rows, description, unit="findings"):
    """Accessible static SVG; each visible bar represents an observed numeric count."""
    import math
    values = [(str(label), max(0.0, float(value)) if math.isfinite(float(value)) else 0.0, color)
              for label, value, color in rows]
    maximum = max((value for _, value, _ in values), default=0) or 1
    height = max(100, 32 + len(values) * 46)
    svg = [f'<svg class="chart" viewBox="0 0 760 {height}" role="img" aria-labelledby="{chart_id}-title {chart_id}-description">',
           f'<title id="{chart_id}-title">{escape(title)}</title>',
           f'<desc id="{chart_id}-description">{escape(description)} ' + escape("; ".join(f"{label}: {value:g} {unit}" for label, value, _ in values)) + '</desc>']
    if not values:
        svg.append('<text x="12" y="45" class="chart-label">No observations available for this chart.</text>')
    for index, (label, value, color) in enumerate(values):
        y = 14 + index * 46
        width = value / maximum * 440
        short_label = label if len(label) <= 27 else label[:24] + '...'
        svg.extend([f'<text x="0" y="{y+19}" class="chart-label">{escape(short_label)}</text>',
                    f'<rect x="235" y="{y}" width="440" height="26" rx="5" fill="#EEEAE2"/>',
                    f'<rect x="235" y="{y}" width="{width:.2f}" height="26" rx="5" fill="{color}" data-value="{value:g}"/>',
                    f'<text x="750" y="{y+19}" text-anchor="end" class="chart-count">{value:g}</text>'])
    svg.append('</svg>')
    return ''.join(svg)


def _section(number, anchor, title, intro=""):
    return f'<section id="{anchor}" class="chapter"><div class="section-heading"><span class="section-number">{number:02}</span><div><div class="eyebrow">Brandilite / evidence &amp; action</div><h2>{escape(title)}</h2></div></div>' + (f'<p class="section-intro">{escape(intro)}</p>' if intro else '')


def _topic(rule):
    prefix = rule.split('.', 1)[0]
    return {"http": "Response health", "robots": "Crawler policy", "sitemap": "Sitemap consistency", "canonical": "Canonical preferences", "indexing": "Indexing directives", "links": "Internal links", "title": "Search presentation", "description": "Search presentation", "schema": "Structured data", "image": "Image accessibility", "heading": "Page structure", "content": "Source content", "entity": "Brand identity", "coverage": "Evidence coverage"}.get(prefix, "Other checks")


def html_report(audit):
    from collections import Counter
    assets = Path(__file__).resolve().parent / 'assets'
    brand_tokens = json.loads((assets / 'brand-tokens.json').read_text(encoding='utf-8'))
    brand_fonts = (assets / 'brand-fonts.css').read_text(encoding='utf-8')
    brand_logo = base64.b64encode((assets / 'brandilite-wordmark.svg').read_bytes()).decode('ascii')
    colors = brand_tokens['colors']
    e = lambda value: escape(str(value))
    pages, findings, evidence = audit['pages'], audit['findings'], audit['evidence']
    evidence_by_id = {item['id']: item for item in evidence}
    severity = Counter(item['severity'] for item in findings)
    themes = Counter(_topic(item['ruleId']) for item in findings)
    classes = Counter(item['classification'] for item in findings)
    page_findings = Counter(item['url'] for item in findings)
    internal = sum(bool(link.get('internal')) for link in audit.get('graph', []))
    known_status = sum(page.get('status') is not None for page in pages)
    source_bytes = audit['coverage'].get('bytesStored')
    coverage = audit['coverage']['status'].replace('_', ' ')
    brand = audit.get('brand') or urlsplit(audit['baseUrl']).hostname or 'Website audit'
    labels = {'observed_defect': 'Observed defect', 'interpretation': 'Interpretation', 'experiment_hypothesis': 'Experiment hypothesis', 'unavailable_evidence': 'Unavailable evidence'}
    css = """
:root{--paper:#F5F1EB;--ink:#111114;--panel:#FFFDF9;--violet:#7157FF;--coral:#FF625C;--lime:#DFFF38;--muted:#66615D;--line:#DDD7CE;color-scheme:light}*{box-sizing:border-box}html{scroll-behavior:auto}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.65 Figtree,Aptos,system-ui,sans-serif}main{max-width:1160px;margin:auto;padding:32px 44px 64px}a{color:#5037B9;text-decoration-thickness:1px;text-underline-offset:3px;overflow-wrap:anywhere}p{margin:10px 0}h1,h2,h3{margin:0;line-height:1.12}h1,h2,.brand{font-family:Georgia,'Times New Roman',serif;font-weight:400}h1{font-size:clamp(42px,6.5vw,82px);max-width:850px;letter-spacing:-.045em}h2{font-size:38px;letter-spacing:-.03em}h3{font-size:20px;line-height:1.3}small,.small{font-size:12px;color:var(--muted)}strong{font-weight:650}.brandbar{display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--ink);padding-bottom:20px;gap:16px}.brand{font-size:33px;letter-spacing:-.05em;display:flex;align-items:center;gap:9px}.brand svg{width:28px;height:28px}.edition{font-size:11px;letter-spacing:.14em;text-transform:uppercase;text-align:right}.eyebrow{font-size:10px;letter-spacing:.16em;text-transform:uppercase;font-weight:650}.cover{padding:55px 0 34px}.cover-kicker{color:#5133BE;margin-bottom:22px}.cover h1 em{font-weight:400;color:var(--violet)}.cover-description{max-width:740px;font-size:18px;line-height:1.6;margin:24px 0}.cover-meta{display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:20px;margin-top:32px;padding:20px 0;border-top:1px solid var(--line)}.cover-meta .eyebrow{color:var(--muted);margin-bottom:5px}.synthetic{background:var(--lime);border:1px solid var(--ink);padding:12px 16px;margin:22px 0;font-size:13px;font-weight:650}.status-banner{display:flex;gap:18px;align-items:center;border:1px solid var(--line);background:var(--panel);padding:18px 20px}.status-mark{background:var(--ink);color:white;padding:6px 10px;font-size:11px;text-transform:uppercase;letter-spacing:.08em;flex-shrink:0}.kpis{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--ink);border-bottom:1px solid var(--ink);margin:28px 0}.kpi{padding:19px 16px;border-right:1px solid var(--line)}.kpi:first-child{padding-left:0}.kpi:last-child{border:0}.kpi b{display:block;font-size:43px;line-height:1.1;font-weight:500;letter-spacing:-.04em}.kpi span{font-size:12px;color:var(--muted)}nav{margin:24px 0 15px;padding:20px;background:var(--ink);color:white}nav .eyebrow{color:var(--lime);margin-bottom:10px}.toc{display:flex;flex-wrap:wrap;gap:10px 22px}.toc a{color:white;font-size:12px}.chapter{padding-top:44px;margin-top:20px;scroll-margin-top:20px}.section-heading{display:flex;gap:17px;align-items:flex-start;margin-bottom:22px}.section-number{font-size:14px;line-height:1;background:var(--lime);border-radius:50%;width:36px;height:36px;display:grid;place-items:center;flex-shrink:0;margin-top:3px}.section-heading .eyebrow{color:var(--muted);margin-bottom:6px}.section-intro{max-width:900px;color:#494540;margin-top:-7px;margin-bottom:24px}.two-col{display:grid;grid-template-columns:1fr 1fr;gap:20px}.panel{padding:24px;background:var(--panel);border:1px solid var(--line);margin:16px 0}.panel h3{margin-bottom:15px}.panel.dark{background:var(--ink);color:white;border-color:var(--ink)}.panel.dark .small{color:#D2CCC5}.panel.dark .eyebrow{color:var(--lime)}.lead{font-family:Georgia,serif;font-size:27px;line-height:1.4}.muted{color:var(--muted)}.chart{display:block;width:100%;height:auto;margin-top:16px;overflow:visible}.chart-label{font:16px system-ui,sans-serif;fill:#45413E}.chart-count{font:600 16px system-ui,sans-serif;fill:#111114}.chart-note{font-size:12px;color:var(--muted);margin-top:8px}.pill{display:inline-block;border:1px solid var(--line);border-radius:20px;padding:3px 9px;font-size:10px;letter-spacing:.04em;vertical-align:middle;background:white}.pill.high{background:#FFE1DC;border-color:#F6B4AA}.pill.medium{background:#EAE3FF;border-color:#CCBFFF}.pill.low{background:#ECE8E2}.pill.info{background:#ECF5D5}.flag{font-size:11px;font-weight:650}.flag.allowed{color:#356341}.flag.blocked{color:#7A3D31}.flag.unknown{color:#66615D}.table-wrap{overflow-x:auto;border:1px solid var(--line);background:var(--panel);margin:18px 0}table{border-collapse:collapse;width:100%;font-size:12px;line-height:1.5}caption{padding:14px;text-align:left;font-weight:650;background:#EAE5DB}th{font-size:10px;text-transform:uppercase;letter-spacing:.06em;text-align:left;background:#EEE9E0;padding:13px 12px;border-bottom:1px solid var(--line)}td{vertical-align:top;padding:13px 12px;border-bottom:1px solid #E7E2DA;overflow-wrap:anywhere}tr:last-child td{border-bottom:0}td .url{display:block;font-size:11px;margin-top:5px}.method-table th{width:32%;background:transparent}.action{background:var(--panel);border:1px solid var(--line);padding:24px;margin:18px 0;break-inside:avoid}.action-top{display:flex;align-items:center;gap:10px;margin-bottom:14px}.action-index{font-size:12px;color:var(--muted);margin-right:auto}.action h3{font-size:22px}.action-grid{display:grid;grid-template-columns:1.2fr 1fr;gap:26px;margin-top:17px}.action-grid .eyebrow{margin-bottom:6px;color:var(--muted)}.proof{background:#F1EDE6;padding:13px 15px;font:12px/1.5 ui-monospace,Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;margin:8px 0}.callout{border-left:4px solid var(--violet);padding:14px 18px;background:#ECE7FF;margin:20px 0;font-size:13px}.check-list{padding:0;list-style:none}.check-list li{padding:10px 0;border-bottom:1px solid var(--line)}.check-list li strong{display:block;font-size:13px}.check-list li span{font-size:12px;color:var(--muted)}.legend{display:flex;flex-wrap:wrap;gap:7px;margin:14px 0}.inventory-title{font-weight:650;display:block}.empty{padding:24px;border:1px dashed #ABA397;background:#FFFDF9;color:var(--muted)}details{border:1px solid var(--line);padding:17px 19px;background:var(--panel);margin:12px 0;break-inside:avoid}summary{font-size:12px;font-weight:650;cursor:pointer;overflow-wrap:anywhere}details pre{font-size:11px;white-space:pre-wrap;word-break:break-word;background:#F1EDE6;padding:12px;line-height:1.5}details .evidence-meta{font-size:11px;color:var(--muted);word-break:break-word}.footer{border-top:1px solid var(--ink);display:flex;justify-content:space-between;gap:20px;padding-top:20px;margin-top:48px;font-size:11px;color:var(--muted)}.footer .brand{font-size:23px;color:var(--ink)}.references{font-size:12px}.references li{margin:6px 0}@page{size:A4;margin:16mm 14mm}@media print{body{background:white;font-size:10px;line-height:1.5}main{padding:0;max-width:none}.brandbar{padding-bottom:12px}.brand{font-size:25px}.edition{font-size:8px}.cover{padding:30px 0 15px}h1{font-size:53px}h2{font-size:27px}h3{font-size:15px}.cover-description{font-size:13px;margin:18px 0}.cover-meta{font-size:10px;padding:12px 0;margin-top:20px}.cover-meta .eyebrow,.eyebrow{font-size:8px}.synthetic{font-size:10px;padding:8px;margin:14px 0}.kpi{padding:13px 10px}.kpi b{font-size:31px}.kpi span,.small{font-size:9px}.kpis{margin:20px 0}.status-banner{padding:12px;gap:12px}.status-mark{font-size:8px}.status-banner p{font-size:10px}nav{padding:12px;margin:18px 0}.toc a{font-size:9px}.chapter{padding-top:27px;margin-top:12px}.section-heading{gap:12px;margin-bottom:16px;break-after:avoid}.section-number{width:26px;height:26px;font-size:10px}.section-intro{font-size:10px;margin-bottom:15px}.panel{padding:17px;margin:10px 0}.panel h3{font-size:14px}.lead{font-size:19px}.two-col{gap:14px}.chart-note{font-size:9px}.action{padding:17px;margin:12px 0}.action h3{font-size:16px}.action-grid{gap:18px}.proof{font-size:9px}.pill{font-size:8px;padding:2px 7px}.table-wrap{overflow:visible}table{font-size:9px}th{font-size:8px;padding:9px 8px}td{padding:9px 8px}td .url{font-size:8px}.callout{font-size:10px;padding:10px 13px}a{color:inherit}thead{display:table-header-group}tr,.panel,.kpis,.status-banner{break-inside:avoid}details pre{font-size:8px}details .evidence-meta,summary{font-size:9px}.footer{font-size:8px}.references{font-size:9px}.cover-break{break-after:page}.print-new-page{break-before:page}.check-list li strong{font-size:10px}.check-list li span{font-size:9px}details{padding:12px;margin:9px 0}}@media(max-width:760px){main{padding:20px}.brandbar{align-items:flex-start}.brand{font-size:28px}.edition{font-size:9px}.cover{padding-top:33px}.cover-meta{grid-template-columns:1fr}.kpis{grid-template-columns:1fr 1fr}.kpi:nth-child(2){border-right:0}.kpi:nth-child(3){border-top:1px solid var(--line);padding-left:0}.kpi:nth-child(4){border-top:1px solid var(--line)}.two-col,.action-grid{grid-template-columns:1fr}.section-number{width:28px;height:28px;font-size:11px}h2{font-size:31px}.chart-label,.chart-count{font-size:16px}.footer{display:block}.status-banner{display:block}.status-mark{display:inline-block;margin-bottom:8px}}
"""
    palette = ':root{' + ';'.join('--' + key + ':' + colors[token] for key, token in [('paper', 'paper'), ('ink', 'ink'), ('panel', 'panel'), ('violet', 'violet'), ('coral', 'coral'), ('lime', 'acid'), ('muted', 'muted'), ('line', 'line')]) + '}'
    typography = "body{font-family:'Figtree',Aptos,system-ui,sans-serif}h1,h2,h3,.lead{font-family:'Perfectly Nostalgic',Georgia,serif;font-weight:400}strong,b{font-weight:700}.brand img{display:block;width:200px;height:auto}.footer .brand img{width:150px}.chart-label{font-family:'Figtree',system-ui,sans-serif;fill:var(--muted)}.chart-count{font-family:'Figtree',system-ui,sans-serif;fill:var(--ink)}@media print{.brand img{width:150px}.footer{display:none!important}}"
    document = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
                '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:; font-src data:; base-uri \'none\'; form-action \'none\'">',
                '<title>' + e(brand) + ' | Brandilite evidence audit</title><style>' + brand_fonts + css + palette + typography + '</style></head><body><main>']
    wordmark = '<div class="brand"><img alt="Brandilite" width="200" height="67" src="data:image/svg+xml;base64,' + brand_logo + '"></div>'
    document.append('<header class="brandbar">' + wordmark + '<div class="edition">SEO &amp; AI discoverability<br>Evidence report / ' + e(audit['observedAt'][:10]) + '</div></header><div class="cover-break">')
    if audit['synthetic']:
        document.append('<aside class="synthetic">SYNTHETIC DEMONSTRATION &mdash; invented brand, source files and example results. No live search performance is represented.</aside>')
    document.append('<div class="cover"><div class="eyebrow cover-kicker">Your evidence. A clearer next move.</div><h1>Clarity for search.<br><em>Confidence to improve.</em></h1><p class="cover-description">A practical SEO and AI discoverability audit for <strong>' + e(brand) + '</strong> &mdash; connecting what was observed, what needs review and the next action to take.</p>')
    document.append('<div class="cover-meta"><div><div class="eyebrow">Audited website</div>' + _html_link(audit['baseUrl']) + '</div><div><div class="eyebrow">Evidence observed</div>' + e(audit['observedAt']) + '</div><div><div class="eyebrow">Collection method</div>' + e(audit['method'].replace('_', ' ')) + '</div></div></div>')
    for_count = sum(severity[s] for s in ('high', 'medium'))
    document.append('<div class="kpis">' + ''.join('<div class="kpi"><b>' + e(value) + '</b><span>' + e(label) + '</span></div>' for value, label in [(len(pages), 'source pages in this audit'), (len(findings), 'evidence-linked findings'), (for_count, 'high / medium review items'), (len(evidence), 'retained evidence records')]) + '</div>')
    document.append('<div class="status-banner"><span class="status-mark">' + e(coverage) + '</span><p>' + ('Offline inputs: live HTTP, indexing and engine access were not verified.' if audit['method'] != 'local_direct_http' else 'Public-site source evidence was sampled within declared limits. This is not a complete search-engine or AI visibility measurement.') + '</p></div>')
    sections = [('summary', '01 Executive view'), ('diagnostics', '02 Diagnostic charts'), ('pages', '03 Page inventory'), ('crawlers', '04 Crawler policy'), ('actions', '05 Action plan'), ('scope', '06 Scope & method'), ('appendix', '07 Evidence appendix')]
    document.append('<nav aria-label="Report contents"><div class="eyebrow">Inside this report</div><div class="toc">' + ''.join(f'<a href="#{anchor}">{e(label)}</a>' for anchor, label in sections) + '</div></nav></div>')
    document.append(_section(1, 'summary', 'The executive view', 'A grounded review order, based on the evidence available in this audit. Severity is a technical triage label, not an estimate of rankings, traffic or revenue.'))
    lead = (f'{for_count} high or medium findings deserve review first.' if for_count else ('The collected evidence contains lower-priority review items.' if findings else 'No configured issues were found in the collected evidence.'))
    document.append('<div class="two-col"><div class="panel dark"><div class="eyebrow">What stands out</div><p class="lead">' + e(lead) + '</p><p class="small">' + e(f'{len(pages)} pages and {internal} internal link relationships were available. {len(audit["errors"])} collection errors and {len(audit["skipped"])} exclusions are disclosed later.') + '</p></div><div class="panel"><h3>Start with these decisions</h3><ol>')
    if findings:
        for item in findings[:3]:
            document.append('<li><strong>' + e(item['title']) + '</strong><br><span class="small">' + e(item['remedy']) + '</span></li>')
    else:
        document.append('<li>Verify that the supplied or crawled pages match the business-critical scope.</li><li>Review missing evidence before treating the result as a wider site conclusion.</li><li>Keep this baseline and compare an equivalent collection after changes.</li>')
    document.append('</ol></div></div><div class="callout"><strong>What this report can establish.</strong> Source markup and declared policies can reveal technical opportunities. Actual AI citations, engine indexing, rankings, backlinks and real-user performance were not measured by this local report.</div></section>')
    document.append(_section(2, 'diagnostics', 'The diagnostic picture', 'These charts count collected findings and page evidence. A larger bar means more observed items or source words; it is not an optimization score or a content-length target.'))
    document.append('<div class="panel"><h3>Findings by priority</h3>' + _bar_chart('severity-chart', 'Finding counts by severity', [(label, severity[key], color) for key, label, color in [('high', 'High', '#FF625C'), ('medium', 'Medium', '#7157FF'), ('low', 'Low', '#9B948A'), ('info', 'Informational', '#B8CE71')]], 'Counts from the retained finding list, not a ranking score.') + '<p class="chart-note">One page can contain several findings. Informational items may describe an intentional policy or unavailable evidence.</p></div>')
    document.append('<div class="panel"><h3>Where the review work is concentrated</h3>' + _bar_chart('themes-chart', 'Finding counts by technical theme', [(label, count, '#7157FF') for label, count in themes.most_common(8)], 'Groups of detected findings; top eight themes shown.') + '<p class="chart-note">Themes group rule IDs to support planning. They do not imply a measured engine preference.</p></div>')
    if pages:
        text_pages = sorted(pages, key=lambda page: page['parsed'].get('wordCount', 0), reverse=True)[:10]
        document.append('<div class="panel"><h3>Readable text present in source HTML</h3>' + _bar_chart('source-text-chart', 'Extracted source word counts', [(urlsplit(page['url']).path or '/', page['parsed'].get('wordCount', 0), '#4E4760') for page in text_pages], 'Observed extracted source word count. This is not rendered content or an ideal word-count target.', 'words') + f'<p class="chart-note">Showing {len(text_pages)} of {len(pages)} pages, ordered by source word count. JavaScript-only content requires a separate rendered review.</p></div>')
    document.append('</section>')
    document.append(_section(3, 'pages', 'Page-by-page evidence', 'Use this inventory to connect review priorities to the pages your customers actually use. Live HTTP responses remain unverified when the evidence comes from offline files.'))
    if pages:
        document.append('<div class="table-wrap"><table><caption>Collected page inventory &mdash; ' + e(len(pages)) + ' pages</caption><thead><tr><th scope="col">Page / observed title</th><th scope="col">HTTP</th><th scope="col">Source words</th><th scope="col">Findings</th><th scope="col">Canonical / directives</th></tr></thead><tbody>')
        for page in pages:
            parsed = page['parsed']; canonical = parsed.get('canonicals', [])
            directives = '; '.join(item['agent'] + ': ' + item['content'] for item in parsed.get('metaRobots', [])) or 'No meta directive observed'
            http = str(page['status']) if page.get('status') is not None else 'Not verified'
            document.append('<tr><td><span class="inventory-title">' + e(parsed.get('title') or 'No HTML title observed') + '</span><span class="url">' + _html_link(page['url']) + '</span></td><td>' + e(http) + '</td><td>' + e(parsed.get('wordCount', 0)) + '</td><td>' + e(page_findings[page['url']]) + '</td><td>' + (e('; '.join(canonical)) if canonical else 'Not declared in HTML') + '<br><span class="small">' + e(directives) + '</span></td></tr>')
        document.append('</tbody></table></div>')
    else:
        document.append('<p class="empty">No HTML page evidence was available. Collection errors and missing scope must be resolved before page-level conclusions.</p>')
    document.append('</section>')
    document.append(_section(4, 'crawlers', 'AI crawler policy, by purpose', 'Search discovery, model training and user-directed retrieval have different controls. This section describes the declared policy for the starting URL; it does not prove actual engine access through a WAF or a live citation.'))
    matrix = next((item for item in evidence if item['kind'] == 'bot_policy_matrix'), None)
    purposes = {'google_search_including_ai_overviews_and_ai_mode': 'Google Search, including AI features', 'openai_search': 'ChatGPT search discovery', 'openai_training': 'Model-training preference', 'openai_user_directed_fetch': 'User-directed retrieval', 'anthropic_search': 'Claude search discovery', 'anthropic_training': 'Model-training preference', 'anthropic_user_directed_fetch': 'User-directed retrieval', 'perplexity_search': 'Perplexity search discovery', 'perplexity_user_directed_fetch': 'User-directed retrieval', 'google_other_ai_training_and_grounding': 'Other Google AI training / grounding'}
    if matrix:
        document.append('<div class="table-wrap"><table><caption>Declared starting-page policy from ' + e(matrix['url']) + '</caption><thead><tr><th scope="col">Agent / token</th><th scope="col">Documented purpose</th><th scope="col">Declared policy</th><th scope="col">Actual access</th></tr></thead><tbody>')
        for check in matrix['value'].get('checks', []):
            allowed = check.get('declaredAllowed'); flag = 'allowed' if allowed is True else 'blocked' if allowed is False else 'unknown'
            value = 'Allowed by supplied rules' if allowed is True else 'Restricted by supplied rules' if allowed is False else 'Policy unavailable'
            document.append('<tr><td><strong>' + e(check['agent']) + '</strong></td><td>' + e(purposes.get(check['purpose'], check['purpose'].replace('_', ' '))) + '</td><td><span class="flag ' + flag + '">' + e(value) + '</span></td><td>Not verified</td></tr>')
        document.append('</tbody></table></div>')
    else:
        document.append('<p class="empty">No robots policy matrix is available. Supply robots.txt or collect it within an authorized local crawl; missing policy evidence is not a confirmed engine block.</p>')
    document.append('<div class="callout"><strong>Keep publisher choices intact.</strong> A training opt-out is not automatically a search-discovery problem. User-directed fetchers may apply different robots behavior. Google Search AI features use ordinary Search eligibility; missing llms.txt or special AI schema is not a critical defect.</div></section>')
    document.append(_section(5, 'actions', 'A practical action plan', 'Each action links to a retained observation. Review business intent before changing exclusions, canonicals or crawler preferences; proposed work does not publish anything.'))
    if findings:
        for index, item in enumerate(findings, 1):
            proof = [evidence_by_id[key] for key in item['evidence'] if key in evidence_by_id]
            value = json.dumps(proof[0]['value'], ensure_ascii=False, indent=2) if proof else 'The evidence record was not supplied.'
            excerpt = value[:1500] + ('\n[Preview shortened; see the complete appendix.]' if len(value) > 1500 else '')
            priority = item['severity'] if item['severity'] in ('high', 'medium', 'low', 'info') else 'info'
            document.append('<article class="action"><div class="action-top"><span class="action-index">ACTION ' + f'{index:02}' + ' / ' + e(_topic(item['ruleId'])) + '</span><span class="pill ' + priority + '">' + e(priority.upper()) + '</span><span class="pill">' + e(labels.get(item['classification'], item['classification'])) + '</span></div><h3>' + e(item['title']) + '</h3><p class="small">' + _html_link(item['url']) + '</p><div class="action-grid"><div><div class="eyebrow">Recommended next step</div><p>' + e(item['remedy']) + '</p><p class="small">Confirm the intended behavior, apply the reviewed change and recheck the same URL and rule.</p></div><div><div class="eyebrow">What was observed</div><pre class="proof">' + e(excerpt) + '</pre></div></div><p class="small">Rule ' + e(item['ruleId']) + ' &middot; Evidence ' + ', '.join('<a href="#evidence-' + e(key) + '">' + e(key) + '</a>' for key in item['evidence']) + ' &middot; ' + e(item['observedAt']) + '</p></article>')
    else:
        document.append('<p class="empty">No configured issues were detected in the available evidence. This is not a site-wide all-clear; review the coverage before choosing the next check.</p>')
    document.append('</section>')
    if audit.get('gsc'):
        rows = audit['gsc'].get('rows', [])
        clicks = sum(row.get('clicks') or 0 for row in rows); impressions = sum(row.get('impressions') or 0 for row in rows)
        document.append('<section class="chapter"><div class="panel"><div class="eyebrow">Supplementary owner-supplied data</div><h2>Search Console context</h2><p>Totals below sum the imported rows only; they are not verified property-wide totals or AI-feature attribution.</p><div class="kpis" style="grid-template-columns:repeat(3,1fr)">' + ''.join('<div class="kpi"><b>' + e(f'{value:g}') + '</b><span>' + e(label) + '</span></div>' for value, label in [(len(rows), 'imported rows'), (clicks, 'clicks in these rows'), (impressions, 'impressions in these rows')]) + '</div><div class="table-wrap"><table><caption>Imported query/page/date rows &mdash; first 20 shown</caption><thead><tr><th scope="col">Supplied dimension</th><th scope="col">Clicks</th><th scope="col">Impressions</th><th scope="col">Position</th></tr></thead><tbody>')
        for row in rows[:20]:
            document.append('<tr><td>' + e(row.get('dimension', '')) + '</td><td>' + e(row.get('clicks') if row.get('clicks') is not None else 'Unavailable') + '</td><td>' + e(row.get('impressions') if row.get('impressions') is not None else 'Unavailable') + '</td><td>' + e(row.get('position') if row.get('position') is not None else 'Unavailable') + '</td></tr>')
        document.append('</tbody></table></div><p class="small">Generic GSC Web exports combine ordinary and Google AI-feature traffic. Property, dates and filters were not independently verified.</p></div></section>')
    for dataset in audit.get('externalEvidence', []):
        document.append(_external_html(dataset))
    document.append(_section(6, 'scope', 'Scope, provenance & limits', 'A useful audit makes its blind spots as visible as its findings. These details determine what can be compared and what requires a separate investigation.'))
    facts = [('Coverage state', coverage), ('Method', audit['method']), ('Method version', audit['methodVersion']), ('Tool version', audit['toolVersion']), ('Observed at (UTC)', audit['observedAt']), ('Page evidence', str(len(pages))), ('Pages with observed HTTP status', f'{known_status} / {len(pages)}'), ('Internal link relationships', str(internal)), ('Sitemap URLs supplied/discovered', str(len(audit.get('sitemapUrls', [])))), ('Raw source bytes retained', str(source_bytes) if source_bytes is not None else 'Unavailable'), ('Operator requests / paid API use', '0 / none'), ('AI answer visibility / indexing', 'Not measured / not verified')]
    document.append('<div class="table-wrap"><table class="method-table"><caption>Collection and method record</caption><tbody>' + ''.join('<tr><th scope="row">' + e(label) + '</th><td>' + e(value) + '</td></tr>' for label, value in facts) + '</tbody></table></div>')
    document.append('<div class="two-col"><div class="panel"><h3>Evidence classifications</h3><ul class="check-list">' + ''.join('<li><strong>' + e(label) + ': ' + e(classes[key]) + '</strong><span>' + e(description) + '</span></li>' for key, label, description in [('observed_defect', 'Observed defects', 'A configured technical condition was present in the collected material.'), ('interpretation', 'Interpretations', 'A reviewer must assess the page purpose or publisher intent.'), ('experiment_hypothesis', 'Experiment hypotheses', 'A proposed test; no result or causal effect is implied.'), ('unavailable_evidence', 'Unavailable evidence', 'The required observation was not supplied or collected.')]) + '</ul></div><div class="panel"><h3>Collection boundaries</h3><ul>')
    for limit in audit['coverage'].get('limitations', []):
        document.append('<li>' + e(limit) + '</li>')
    document.append('<li>Source checks do not confirm engine indexing, actual citations or ranking gains.</li><li>Equivalent scope and methodology are required for a meaningful later comparison.</li><li>All report generation is local; no external fonts, scripts, images or renderer are required.</li></ul></div></div>')
    for key, title, value_key in [('errors', 'Collection errors', 'error'), ('skipped', 'Excluded URLs', 'reason')]:
        rows = audit.get(key, [])
        document.append('<h3>' + e(title) + ' <span class="pill">' + str(len(rows)) + '</span></h3>')
        if rows:
            document.append('<div class="table-wrap"><table><thead><tr><th scope="col">URL</th><th scope="col">Reason</th></tr></thead><tbody>' + ''.join('<tr><td>' + e(row['url']) + '</td><td>' + e(row[value_key]) + '</td></tr>' for row in rows[:100]) + '</tbody></table></div>')
            if len(rows) > 100:
                document.append('<p class="small">First 100 shown; the audit JSON retains every recorded entry.</p>')
        else:
            document.append('<p class="small">None recorded within this collection. This does not establish undiscovered scope.</p>')
    document.append('</section>')
    document.append(_section(7, 'appendix', 'The evidence behind the advice', 'Retained values, source file references and observation methods make this report reviewable. Raw page HTML is never executed or embedded in this report.'))
    if not evidence:
        document.append('<p class="empty">No evidence records are available. Do not interpret an empty appendix as successful validation.</p>')
    for item in evidence:
        document.append('<details open id="evidence-' + e(item['id']) + '"><summary>' + e(item['id']) + ' / ' + e(item['kind'].replace('_', ' ')) + '</summary><p class="evidence-meta">' + _html_link(item['url']) + '<br>' + e(item.get('observedAt', audit['observedAt'])) + ' &middot; ' + e(item.get('method', audit['method'])) + ('<br>Local artifact: ' + e(item['rawPath']) if item.get('rawPath') else '') + ('<br>SHA-256: ' + e(item['sha256']) if item.get('sha256') else '') + '</p><pre>' + e(json.dumps(item['value'], ensure_ascii=False, indent=2)) + '</pre></details>')
    document.append('<h3>Official method references</h3><p class="small">Rule references last checked November 15, 2026. Provider policies may change.</p><ul class="references">' + ''.join('<li>' + _html_link(url, label) + '</li>' for label, url in REFERENCES) + '</ul><p class="small">' + e(DISCLAIMER) + '</p></section>')
    document.append('<footer class="footer">' + wordmark + '<div>Evidence first. Practical next steps.<br>Local report &middot; ' + e(audit['schema']) + '<br>Print &rarr; Save as PDF in your local browser.</div></footer></main></body></html>')
    return ''.join(document)


def _external_html(dataset):
    """Separate panels for distinct kinds of supplied evidence."""
    e = lambda value: escape(str(value), quote=True)
    rows = dataset['rows']; coverage = dataset['coverage']
    parts = ['<section class="chapter"><div class="panel"><div class="eyebrow">Owner-supplied evidence</div><h2>' + e(dataset['label']) + '</h2><p>This panel interprets a supplied file. Brandilite did not contact the provider or verify the property. Its metrics are separate from the source-page audit.</p><dl class="method-table">']
    for name, value in {**dataset['metadata'], 'importedAt': dataset.get('importedAt'), 'sourceFile': dataset['source'].get('fileName'), 'sourceSha256': dataset['source']['sha256'], 'coverage': coverage.get('status'), 'importedRows': len(rows), 'rejectedRows': coverage.get('rejectedRows', 0)}.items():
        parts.append('<dt><strong>' + e(name) + '</strong></dt><dd>' + e(value if value is not None else 'Unavailable') + '</dd>')
    parts.append('</dl><ul>')
    parts.extend('<li>' + e(limit) + '</li>' for limit in coverage['limitations'])
    parts.append('</ul>')
    metric = 'impressions' if dataset['kind'] == 'gsc-ai' else 'citations' if dataset['kind'] == 'bing-ai' else None
    numeric = [(next((str(row[key]) for key in ('toppages', 'pages', 'page', 'url', 'groundingquery', 'query', 'date', 'country', 'device') if row.get(key)), 'Supplied row ' + str(index + 1)), row[metric], '#7157FF') for index, row in enumerate(rows) if metric and isinstance(row.get(metric), (int, float)) and not row.get('zeroMayRepresentUnavailable')]
    if numeric:
        parts.append(_bar_chart('import-' + dataset['source']['sha256'][:12], 'Values in supplied rows', sorted(numeric, key=lambda item: item[1], reverse=True)[:10], 'Top supplied rows only. No cross-provider total, full-site coverage or causal effect is inferred.', metric))
    if rows:
        keys = list(dict.fromkeys(key for row in rows[:50] for key in row))
        parts.append('<div class="table-wrap"><table><caption>First ' + e(min(50, len(rows))) + ' of ' + e(len(rows)) + ' normalized rows; full data in JSON/CSV</caption><thead><tr>' + ''.join('<th scope="col">' + e(key) + '</th>' for key in keys) + '</tr></thead><tbody>')
        for row in rows[:50]:
            parts.append('<tr>' + ''.join('<td>' + e(row.get(key) if row.get(key) is not None else 'Unavailable') + '</td>' for key in keys) + '</tr>')
        parts.append('</tbody></table></div>')
    else:
        parts.append('<p class="empty">No usable measurements or rows are available in the supplied file.</p>')
    parts.append('</div></section>')
    return ''.join(parts)


def write_reports(audit, output, formats="all"):
    folder = Path(output)
    folder.mkdir(parents=True, exist_ok=True)
    selected = {"html", "markdown", "json", "csv"} if formats == "all" else {formats}
    results = []
    if "json" in selected:
        results.append(save_audit(audit, folder))
    if "html" in selected:
        path = folder / "report.html"
        path.write_text(html_report(audit), encoding="utf-8")
        results.append(path)
    if "markdown" in selected:
        path = folder / "report.md"
        path.write_text(markdown(audit), encoding="utf-8")
        results.append(path)
    if "csv" in selected:
        path = folder / "findings.csv"
        fields = ["id", "ruleId", "severity", "classification", "url", "title", "remedy", "observedAt", "evidence"]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(fields)
            for item in audit["findings"]:
                writer.writerow([_csv_cell(", ".join(item[field]) if isinstance(item[field], list) else item[field]) for field in fields])
        results.append(path)
    return results


def compare(before, after):
    compatibility = []
    for field in ("baseUrl", "methodVersion", "method", "synthetic"):
        if before.get(field) != after.get(field):
            compatibility.append(field + " differs")
    if {page["url"] for page in before["pages"]} != {page["url"] for page in after["pages"]}:
        compatibility.append("page coverage differs; disappearance does not prove a fix")
    old = {item["id"]: item for item in before["findings"]}
    new = {item["id"]: item for item in after["findings"]}
    return {"schema": "brandilite.audit-comparison.v1", "createdAt": utc_now(),
            "beforeObservedAt": before["observedAt"], "afterObservedAt": after["observedAt"],
            "compatible": not compatibility, "compatibilityWarnings": compatibility,
            "new": [new[key] for key in sorted(new.keys() - old.keys())],
            "noLongerObserved": [old[key] for key in sorted(old.keys() - new.keys())],
            "persisting": [new[key] for key in sorted(old.keys() & new.keys())],
            "limitations": ["Observed changes are not proof of ranking, citation gains or causal impact",
                            "No-longer-observed findings require matching page coverage and manual verification"]}


def write_comparison(result, output):
    folder = Path(output)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "comparison.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Brandilite audit comparison", "", f"Comparable: {result['compatible']}", ""]
    lines.extend("- " + _md(item) for item in result["compatibilityWarnings"] + result["limitations"])
    for key, title in (("new", "New findings"), ("noLongerObserved", "No longer observed"), ("persisting", "Persisting findings")):
        lines.extend(["", "## " + title, ""])
        lines.extend("- " + _md(item["title"] + " — " + item["url"]) for item in result[key])
        if not result[key]:
            lines.append("None in this comparison.")
    (folder / "comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

