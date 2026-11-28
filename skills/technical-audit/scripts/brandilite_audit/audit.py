"""Collection, offline import, and evidence-based SEO analysis."""

from collections import Counter, deque
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
from urllib.parse import urljoin, urlsplit

from . import SCHEMA_VERSION, __version__
from .network import FetchError, PublicTransport, allowed_path, in_scope, normalize_evidence_url, normalize_url, origin
from .parsing import RobotsPolicy, parse_html, parse_sitemap


MAX_PAGES = 1000
MAX_SITEMAPS = 10
MAX_SITEMAP_DEPTH = 3
MAX_DISCOVERED_URLS = 10000
MAX_TOTAL_BYTES = 50 * 1024 * 1024
MAX_PAGE_BYTES = 2 * 1024 * 1024
BOT_ROLES = {
    "Googlebot": "google_search_including_ai_overviews_and_ai_mode",
    "OAI-SearchBot": "openai_search", "GPTBot": "openai_training",
    "ChatGPT-User": "openai_user_directed_fetch",
    "Claude-SearchBot": "anthropic_search", "ClaudeBot": "anthropic_training",
    "Claude-User": "anthropic_user_directed_fetch",
    "PerplexityBot": "perplexity_search", "Perplexity-User": "perplexity_user_directed_fetch",
    "Google-Extended": "google_other_ai_training_and_grounding",
}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def digest(value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def new_audit(base_url, method, synthetic=False):
    return {
        "schema": SCHEMA_VERSION, "toolVersion": __version__, "methodVersion": "2026-11-15.1",
        "observedAt": utc_now(), "method": method, "baseUrl": base_url,
        "synthetic": bool(synthetic), "brand": "", "pages": [], "controls": [],
        "sitemapUrls": [], "graph": [], "evidence": [], "findings": [], "gsc": None,
        "errors": [], "skipped": [],
        "coverage": {"status": "partial", "fetchedPages": 0, "discoveredUrls": 0,
                     "pageLimit": None, "scope": "exact origin", "limitations": []},
        "privacy": {"operatorRequests": 0, "telemetry": False, "paidProviders": False,
                    "storage": "local_only", "network": method == "local_direct_http"},
    }


def add_evidence(audit, kind, url, value, *, raw_path=None, sha256=None):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True)
    eid = "ev_" + digest(kind + url + payload)[:20]
    if not any(item["id"] == eid for item in audit["evidence"]):
        item = {"id": eid, "kind": kind, "url": url, "value": value,
                "observedAt": audit["observedAt"], "method": audit["method"]}
        if raw_path:
            item["rawPath"] = raw_path
        if sha256:
            item["sha256"] = sha256
        audit["evidence"].append(item)
    return eid


def add_finding(audit, rule_id, title, severity, url, value, remedy,
                classification="observed_defect", evidence_kind="page_check"):
    evidence_id = add_evidence(audit, evidence_kind, url, value)
    item = {"id": "f_" + digest(rule_id + url)[:20], "ruleId": rule_id, "title": title,
            "severity": severity, "classification": classification, "url": url,
            "evidence": [evidence_id], "remedy": remedy, "observedAt": audit["observedAt"]}
    audit["findings"].append(item)


def save_audit(audit, output):
    folder = Path(output)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "audit.json"
    path.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def load_audit(path):
    source = Path(path)
    if source.is_dir():
        source = source / "audit.json"
    if source.stat().st_size > 100 * 1024 * 1024:
        raise ValueError("Audit input exceeds 100 MiB")
    audit = json.loads(source.read_text(encoding="utf-8-sig"))
    if audit.get("schema") != SCHEMA_VERSION:
        raise ValueError("Unsupported audit schema")
    for field in ("pages", "findings", "evidence", "coverage"):
        if field not in audit:
            raise ValueError(f"Audit is missing {field}")
    external = audit.get("externalEvidence", [])
    if not isinstance(external, list) or len(external) > 20:
        raise ValueError("Invalid external evidence count")
    if external:
        from .imports import validate_evidence
        for item in external:
            validate_evidence(item)
    return audit


def _write_raw(output, body, suffix):
    name = "raw/" + digest(body) + suffix
    location = Path(output) / name
    location.parent.mkdir(parents=True, exist_ok=True)
    if not location.exists():
        location.write_bytes(body)
    return name


def _page(audit, url, status, headers, body, output, redirects=None):
    raw_path = _write_raw(output, body, ".html")
    content = body.decode("utf-8", errors="replace")
    # Use a declared encoding when valid; HTTP defaults otherwise use UTF-8 replacement.
    match = re.search(r"charset\s*=\s*[\"']?([^;\s\"']+)", headers.get("content-type", ""), re.I)
    if match:
        try:
            content = body.decode(match.group(1), errors="replace")
        except LookupError:
            pass
    parsed = parse_html(content, url)
    evidence_id = add_evidence(audit, "source_html", url, {"status": status, "bytes": len(body)},
                               raw_path=raw_path, sha256=digest(body))
    page = {"url": url, "status": status, "headers": headers, "rawPath": raw_path,
            "sha256": digest(body), "sourceEvidenceId": evidence_id,
            "redirects": redirects or [], "parsed": parsed}
    audit["pages"].append(page)
    return page


def crawl(url, output, max_pages=100, *, transport=None):
    if not 1 <= max_pages <= MAX_PAGES:
        raise ValueError(f"max_pages must be between 1 and {MAX_PAGES}")
    base = normalize_url(url)
    transport = transport or PublicTransport()
    audit = new_audit(base, "local_direct_http")
    audit["coverage"]["pageLimit"] = max_pages
    total_bytes = 0
    try:
        response = transport.fetch(origin(base) + "/robots.txt", max_bytes=512 * 1024, scope=base)
        robots = RobotsPolicy(response.body.decode("utf-8", errors="replace"), response.status)
        raw_path = _write_raw(output, response.body, ".robots.txt")
        audit["controls"].append({"kind": "robots", "url": response.url, "status": response.status,
                                  "text": response.body.decode("utf-8", errors="replace"), "rawPath": raw_path})
        total_bytes += len(response.body)
        if response.status not in (200, 404, 410):
            audit["errors"].append({"url": response.url, "error": f"Robots retrieval returned {response.status}; crawl paused conservatively"})
    except (FetchError, OSError) as exc:
        robots = RobotsPolicy(status=0)
        audit["errors"].append({"url": origin(base) + "/robots.txt", "error": str(exc)})
    delay = robots.crawl_delay()
    if delay > 30:
        audit["errors"].append({"url": base, "error": "Crawl-delay exceeds 30 seconds; no requests bypass the policy"})
        robots = RobotsPolicy(status=0)
    elif hasattr(transport, "delay"):
        transport.delay = max(transport.delay, delay)

    queue = deque([base])
    discovered = {base}
    sitemap_queue = deque((item, 0) for item in (robots.sitemaps or [origin(base) + "/sitemap.xml"]))
    sitemap_seen = set()
    while sitemap_queue and robots.allowed(base):
        sitemap_url, depth = sitemap_queue.popleft()
        try:
            sitemap_url = normalize_url(sitemap_url)
            if sitemap_url in sitemap_seen:
                continue
            if not in_scope(sitemap_url, base):
                audit["skipped"].append({"url": sitemap_url, "reason": "cross-origin sitemap"})
                continue
            if len(sitemap_seen) >= MAX_SITEMAPS or depth > MAX_SITEMAP_DEPTH:
                audit["errors"].append({"url": sitemap_url, "error": "Sitemap file/depth limit reached"})
                continue
            sitemap_seen.add(sitemap_url)
            if not robots.allowed(sitemap_url):
                audit["skipped"].append({"url": sitemap_url, "reason": "robots disallows sitemap"})
                continue
            response = transport.fetch(sitemap_url, max_bytes=MAX_PAGE_BYTES, scope=base, hop_allowed=robots.allowed)
            if response.status == 404:
                continue  # A sitemap is optional; absence is not a critical AI defect.
            if response.status != 200:
                raise FetchError(f"Sitemap returned HTTP {response.status}")
            kind, urls = parse_sitemap(response.body)
            total_bytes += len(response.body)
            raw_path = _write_raw(output, response.body, ".sitemap.xml")
            audit["controls"].append({"kind": "sitemap", "url": response.url, "status": response.status,
                                      "sitemapType": kind, "locations": urls, "rawPath": raw_path})
            for item in urls:
                if len(discovered) >= MAX_DISCOVERED_URLS:
                    raise FetchError("Discovered URL limit reached")
                candidate = normalize_url(item)
                if not in_scope(candidate, base):
                    audit["skipped"].append({"url": candidate, "reason": "cross-origin sitemap location"})
                    continue
                if kind == "sitemapindex":
                    sitemap_queue.append((candidate, depth + 1))
                else:
                    audit["sitemapUrls"].append(candidate)
                    if candidate not in discovered:
                        discovered.add(candidate)
                        queue.append(candidate)
        except (FetchError, OSError, ValueError) as exc:
            audit["errors"].append({"url": sitemap_url, "error": str(exc)})

    visited = set()
    while queue and len(visited) < max_pages and total_bytes < MAX_TOTAL_BYTES:
        candidate = queue.popleft()
        if candidate in visited:
            continue
        if not robots.allowed(candidate) or not allowed_path(candidate):
            audit["skipped"].append({"url": candidate, "reason": "robots or interactive-path policy"})
            continue
        visited.add(candidate)
        try:
            response = transport.fetch(candidate, max_bytes=min(MAX_PAGE_BYTES, MAX_TOTAL_BYTES - total_bytes),
                                       scope=base, hop_allowed=robots.allowed)
            if response.status == 429:
                audit["errors"].append({"url": candidate, "error": "HTTP 429 rate limit; crawl stopped without retrying"})
                break
            total_bytes += len(response.body)
            media = response.headers.get("content-type", "").lower()
            if media and not any(kind in media for kind in ("text/html", "application/xhtml+xml")):
                audit["skipped"].append({"url": response.url, "reason": "non-HTML response"})
                continue
            if any(page["url"] == response.url for page in audit["pages"]):
                continue
            page = _page(audit, response.url, response.status, response.headers, response.body, output, response.redirects)
            page_directives = " ".join(item["content"] for item in page["parsed"]["metaRobots"] if item["agent"] == "robots")
            page_directives += " " + response.headers.get("x-robots-tag", "")
            page_nofollow = bool(re.search(r"\b(nofollow|none)\b", page_directives, re.I))
            for link in page["parsed"]["links"]:
                try:
                    target = normalize_url(link["url"])
                except FetchError:
                    continue
                internal = in_scope(target, base)
                audit["graph"].append({"from": page["url"], "to": target, "internal": internal, "rel": link["rel"]})
                if internal and target not in discovered:
                    if len(discovered) >= MAX_DISCOVERED_URLS:
                        audit["errors"].append({"url": target, "error": "Discovered URL limit reached"})
                        break
                    discovered.add(target)
                    if not page_nofollow and "nofollow" not in link["rel"].lower().split():
                        queue.append(target)
        except (FetchError, OSError) as exc:
            audit["errors"].append({"url": candidate, "error": str(exc)})
    audit["sitemapUrls"] = sorted(set(audit["sitemapUrls"]))
    if queue:
        audit["coverage"]["limitations"].append("Page or total byte limit reached; unvisited URLs remain")
    audit["coverage"].update({"fetchedPages": len(audit["pages"]), "attemptedPages": len(visited),
                              "discoveredUrls": len(discovered), "bytesStored": total_bytes})
    audit["coverage"]["limitations"].append("Source HTML only; no JavaScript rendering, engine indexing confirmation, backlinks or AI answer measurement")
    audit["coverage"]["status"] = "partial" if queue or audit["errors"] or audit["skipped"] else "complete_within_discovered_scope"
    analyze(audit)
    save_audit(audit, output)
    return audit


def import_offline(source, output, base_url="https://offline.example/", *, robots=None, sitemaps=(), gsc=None, brand="", synthetic=False, external_evidence=()):
    source = Path(source)
    if source.is_file() and source.suffix.lower() == ".json":
        audit = load_audit(source)
        root = source.parent.resolve()
        destination = Path(output).resolve()
        for item in audit["pages"] + audit["controls"]:
            raw = item.get("rawPath")
            if not raw:
                continue
            artifact = (root / raw).resolve()
            target = (destination / raw).resolve()
            if not artifact.is_relative_to(root) or not target.is_relative_to(destination):
                raise ValueError("Raw evidence path escapes the audit directory")
            if artifact.is_file() and artifact != target:
                if artifact.stat().st_size > MAX_PAGE_BYTES:
                    raise ValueError("Raw evidence artifact exceeds byte limit")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(artifact, target)
        audit["method"] = "offline_reanalysis"
        audit["privacy"]["network"] = False
    else:
        base = normalize_evidence_url(base_url)
        audit = new_audit(base, "offline_import", synthetic)
        files = sorted(source.rglob("*.html")) if source.is_dir() else [source]
        if len(files) > MAX_PAGES:
            raise ValueError("Offline import exceeds 1000 HTML files")
        total = 0
        for file in files:
            if file.suffix.lower() not in (".html", ".htm"):
                continue
            body = file.read_bytes()
            total += len(body)
            if len(body) > MAX_PAGE_BYTES or total > MAX_TOTAL_BYTES:
                raise ValueError("Offline HTML byte limit exceeded")
            relative = file.relative_to(source).as_posix() if source.is_dir() else file.name
            relative = "" if relative == "index.html" else relative
            page_url = urljoin(base.rstrip("/") + "/", relative)
            page = _page(audit, page_url, None, {}, body, output)
            for link in page["parsed"]["links"]:
                try:
                    target = normalize_evidence_url(link["url"])
                    audit["graph"].append({"from": page_url, "to": target, "internal": in_scope(target, base), "rel": link["rel"]})
                except FetchError:
                    continue
        audit["coverage"].update({"fetchedPages": len(audit["pages"]), "discoveredUrls": len(audit["pages"]),
                                  "status": "partial", "bytesStored": total})
        audit["coverage"]["limitations"] = ["Offline files; live HTTP status, headers, fetchability and indexing were not verified"]
    audit["brand"] = brand or audit.get("brand", "")
    audit["synthetic"] = bool(synthetic or audit.get("synthetic"))
    if robots:
        body = Path(robots).read_bytes()
        if len(body) > 512 * 1024:
            raise ValueError("Robots import exceeds 512 KiB")
        audit["controls"] = [item for item in audit["controls"] if item["kind"] != "robots"]
        audit["controls"].append({"kind": "robots", "url": origin(audit["baseUrl"]) + "/robots.txt", "status": 200,
                                  "text": body.decode("utf-8-sig", errors="replace"), "rawPath": _write_raw(output, body, ".robots.txt")})
    for sitemap in sitemaps:
        if len([x for x in audit["controls"] if x["kind"] == "sitemap"]) >= MAX_SITEMAPS:
            raise ValueError("Offline sitemap file limit exceeded")
        body = Path(sitemap).read_bytes()
        kind, urls = parse_sitemap(body)
        for url in urls:
            normalize_evidence_url(url)
        audit["controls"].append({"kind": "sitemap", "url": origin(audit["baseUrl"]) + "/" + Path(sitemap).name,
                                  "status": 200, "sitemapType": kind, "locations": urls,
                                  "rawPath": _write_raw(output, body, ".sitemap.xml")})
        if kind == "urlset":
            audit["sitemapUrls"].extend(urls)
    if gsc:
        audit["gsc"] = import_gsc(gsc)
    if external_evidence:
        from .imports import validate_evidence
        if len(audit.get("externalEvidence", [])) + len(external_evidence) > 20:
            raise ValueError("At most 20 separate first-party evidence datasets can be attached")
        audit.setdefault("externalEvidence", []).extend(validate_evidence(item) for item in external_evidence)
        if len(json.dumps(audit["externalEvidence"], ensure_ascii=False).encode("utf-8")) > 20 * 1024 * 1024:
            raise ValueError("Combined external evidence exceeds 20 MiB")
        audit["synthetic"] = bool(audit["synthetic"] or any(item.get("synthetic") for item in external_evidence))
    audit["sitemapUrls"] = sorted(set(audit["sitemapUrls"]))
    analyze(audit)
    save_audit(audit, output)
    return audit


def import_gsc(path):
    path = Path(path)
    if path.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("GSC CSV exceeds 10 MiB")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) > 50000:
        raise ValueError("GSC CSV exceeds 50000 rows")
    result = []
    for row in rows:
        normalized = {str(k).strip().lower(): (v or "").strip() for k, v in row.items() if k is not None}
        item = {"dimension": next((normalized[k] for k in ("top queries", "query", "top pages", "page", "date") if k in normalized), "")}
        for field in ("clicks", "impressions", "ctr", "position"):
            raw = normalized.get(field, "").replace(",", "")
            try:
                number = float(raw.rstrip("%"))
                item[field] = number / 100 if field == "ctr" and raw.endswith("%") else number
            except ValueError:
                item[field] = None
        result.append(item)
    return {"method": "offline_gsc_csv", "rows": result, "rowCount": len(result),
            "limitations": ["User-supplied export; dates/property/search type not independently verified",
                            "AI Overviews and AI Mode cannot be isolated from a generic Web performance CSV"]}


def analyze(audit):
    audit["findings"] = []
    # Retain raw source evidence; derived check evidence is rebuilt without stale entries.
    audit["evidence"] = [item for item in audit["evidence"] if item["kind"] == "source_html"]
    pages = {page["url"]: page for page in audit["pages"]}
    titles = Counter(page["parsed"]["title"].casefold() for page in pages.values() if page["parsed"]["title"])
    descriptions = Counter(page["parsed"]["description"].casefold() for page in pages.values() if page["parsed"]["description"])
    for url, page in pages.items():
        parsed = page["parsed"]
        def finding(rule, title, severity, value, remedy, classification="observed_defect"):
            add_finding(audit, rule, title, severity, url, value, remedy, classification)
        if (page["status"] or 0) >= 400:
            finding("http.error", f"Page returns HTTP {page['status']}", "high", {"status": page["status"]}, "Restore the intended page, update links, or document the removal")
        if not parsed["title"]:
            finding("title.missing", "Page title is missing", "medium", {"title": ""}, "Add a unique descriptive HTML title")
        elif titles[parsed["title"].casefold()] > 1:
            finding("title.duplicate", "Title duplicates another imported/crawled page", "medium", {"title": parsed["title"]}, "Differentiate titles to match each page's purpose")
        if not parsed["description"]:
            finding("description.missing", "Meta description is missing", "low", {"description": ""}, "Write a useful page-specific summary; search engines may choose another snippet")
        elif descriptions[parsed["description"].casefold()] > 1:
            finding("description.duplicate", "Description duplicates another page", "low", {"description": parsed["description"]}, "Give distinct pages distinct summaries")
        if not parsed["h1"]:
            finding("heading.h1_missing", "Primary heading is missing", "low", {"h1": ""}, "Use a visible descriptive primary heading")
        if not parsed["canonicals"]:
            finding("canonical.missing", "Canonical preference is not declared", "low", {"canonicals": []}, "Review duplicate URL variants and declare a canonical where appropriate", "interpretation")
        elif len(parsed["canonicals"]) > 1:
            finding("canonical.multiple", "Multiple canonical links are declared", "medium", {"canonicals": parsed["canonicals"]}, "Keep one consistent canonical preference")
        for canonical in parsed["canonicals"]:
            if canonical in pages and (pages[canonical]["status"] or 0) >= 400:
                finding("canonical.error_target", "Canonical points at an observed error page", "high", {"canonical": canonical, "status": pages[canonical]["status"]}, "Point to the intended available canonical page")
        directives = " ".join(item["content"] for item in parsed["metaRobots"])
        directives += " " + page["headers"].get("x-robots-tag", "")
        if re.search(r"\b(noindex|none)\b", directives, re.I):
            finding("indexing.noindex", "A noindex directive is present", "info", {"directives": directives.strip()}, "Confirm this exclusion is intentional; do not remove private-page protections blindly")
        missing_alts = sum(1 for item in parsed["images"] if item["alt"] is None)
        if missing_alts:
            finding("image.alt_missing", "Images omit the alt attribute", "low", {"count": missing_alts}, "Describe informative images; use empty alt for decorative images")
        if any(not item["valid"] for item in parsed["schemas"]):
            finding("schema.invalid_json", "JSON-LD contains invalid JSON", "medium", {"invalidBlocks": sum(not x["valid"] for x in parsed["schemas"])}, "Correct JSON syntax and ensure markup matches visible facts")
        for family, check in parsed.get("entityChecks", {}).get("entities", {}).items():
            if check["missing"]:
                finding("schema.review_" + family.lower(), "Review " + family + " details", "info",
                        {"entityType": family, "declaredNodes": check["nodes"], "suggestedProperties": check["missing"]},
                        "Check the visible page and add appropriate, verifiable identity or contact details.", "interpretation")
        if parsed["wordCount"] < 40 and page["status"] in (200, None):
            finding("content.little_source_text", "Little main text is present in source HTML", "low", {"wordCount": parsed["wordCount"]}, "Review the page's purpose and rendered output; expose important text in accessible source HTML", "interpretation")
        if audit.get("brand") and audit["brand"].casefold() not in parsed["text"].casefold() and url == audit["baseUrl"]:
            finding("entity.brand_unclear", "Brand name is absent from extracted homepage text", "low", {"brand": audit["brand"]}, "Make the brand's identity and offering clear in visible page content", "interpretation")
        for link in parsed["links"]:
            try:
                target = normalize_evidence_url(link["url"])
            except FetchError:
                continue
            if target in pages and (pages[target]["status"] or 0) >= 400:
                finding("links.broken_internal", "Internal link points to an observed error page", "medium", {"target": target, "status": pages[target]["status"]}, "Repair the destination or link to an appropriate existing page")
                break
    for url in audit.get("sitemapUrls", []):
        page = pages.get(url)
        if page and ((page["status"] or 0) >= 400 or any(re.search(r"\b(noindex|none)\b", x["content"], re.I) for x in page["parsed"]["metaRobots"])):
            add_finding(audit, "sitemap.ineligible_url", "Sitemap lists an observed error/noindex URL", "medium", url,
                        {"status": page["status"], "metaRobots": page["parsed"]["metaRobots"]}, "List intended indexable canonical URLs in the sitemap")
    robot_controls = [control for control in audit["controls"] if control["kind"] == "robots"]
    if robot_controls:
        control = robot_controls[-1]
        policy = RobotsPolicy(control["text"], control["status"])
        known_policy = control["status"] in (200, 404, 410)
        checks = [{"agent": agent, "purpose": role, "declaredAllowed": policy.allowed(audit["baseUrl"], agent) if known_policy else None} for agent, role in BOT_ROLES.items()]
        add_evidence(audit, "bot_policy_matrix", control["url"], {"checks": checks,
                     "limitations": "Declared rules only; not proof of engine fetchability. User-directed fetchers may apply different robots behavior; training and search controls are distinct."}, raw_path=control.get("rawPath"))
        for item in checks:
            if item["declaredAllowed"] is False and item["purpose"] in ("google_search_including_ai_overviews_and_ai_mode", "openai_search", "anthropic_search", "perplexity_search"):
                add_finding(audit, "robots.search_policy." + item["agent"].lower(), f"Robots policy restricts {item['agent']} on the starting page", "medium", audit["baseUrl"], item,
                            "Confirm the publisher's intended search-access policy; propose changes for review without changing training preferences", "interpretation", "robots_check")
        if not known_policy:
            add_finding(audit, "robots.unavailable", "Robots policy could not be established", "info", control["url"], {"status": control["status"]},
                        "Review retrieval failures; do not treat an inaccessible policy as a declared engine block", "unavailable_evidence")
    else:
        add_finding(audit, "robots.unavailable", "Robots policy was not supplied or verified", "info", audit["baseUrl"], {"control": "missing"},
                    "Import robots.txt or perform an authorized local crawl", "unavailable_evidence")
    if not pages:
        add_finding(audit, "coverage.no_pages", "No HTML pages were collected", "info", audit["baseUrl"], {"pages": 0}, "Review collection errors and supplied scope", "unavailable_evidence")
    audit["findings"].sort(key=lambda item: ({"high": 0, "medium": 1, "low": 2, "info": 3}[item["severity"]], item["url"], item["ruleId"]))
    return audit
