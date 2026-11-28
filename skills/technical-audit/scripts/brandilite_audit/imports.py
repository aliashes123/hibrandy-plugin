"""Bounded, file-only evidence adapters. No API client or network.

Imported data is an owner-supplied observation, never an independently verified
property, a complete answer log, or a new consumer-search measurement.
"""

import csv
from datetime import date, datetime, timezone
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re
from urllib.parse import urlsplit

KINDS = ("gsc-ai", "bing-ai", "url-inspection", "lighthouse", "crux", "keyword-research", "backlinks")
RESEARCH_KINDS = ("keyword-research", "backlinks")
SCHEMA = "brandilite.evidence.v1"
MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 50_000
MAX_RESEARCH_ROWS = 2_000
MAX_CELL = 4096
REFERENCES = {
    "gsc-ai": "https://support.google.com/webmasters/answer/16984139",
    "bing-ai": "https://www.bing.com/webmasters/help/ai-performance-9f8e7d6c",
    "url-inspection": "https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect",
    "lighthouse": "https://developer.chrome.com/docs/lighthouse/overview",
    "crux": "https://developer.chrome.com/docs/crux/api",
    "keyword-research": "https://dataforseo.com/help-center/what-is-keyword-difficulty-and-how-is-it-calculated",
    "backlinks": "https://support.google.com/webmasters/answer/9049606",
}
LABELS = {
    "gsc-ai": "Google Search generative AI impressions",
    "bing-ai": "Microsoft ecosystem AI citation evidence",
    "url-inspection": "Google indexed-version inspection evidence",
    "lighthouse": "Lighthouse lab diagnostics",
    "crux": "Chrome UX Report field performance",
    "keyword-research": "Keyword demand and competition",
    "backlinks": "Backlink sample",
}


def _text(value, limit=MAX_CELL):
    if value is None:
        return None
    if not isinstance(value, (str, int, float, bool)):
        raise ValueError("Expected a scalar evidence value")
    text = str(value).strip()
    if len(text) > limit:
        raise ValueError("Evidence cell exceeds the character limit")
    return text


def _number(value, *, integer=False, maximum=None):
    text = _text(value)
    if text is None or text.casefold() in ("", "-", "~", "n/a", "na", "null", "not available"):
        return None
    # Accept unambiguous English export thousands separators, not decimal commas.
    if "," in text:
        if not re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?%?", text):
            raise ValueError("Unsupported numeric locale; use an English export")
        text = text.replace(",", "")
    try:
        result = float(text.removesuffix("%"))
    except ValueError as exc:
        raise ValueError("Invalid evidence number") from exc
    if not math.isfinite(result) or result < 0 or (integer and not result.is_integer()) or (maximum is not None and result > maximum):
        raise ValueError("Evidence number is outside the supported range")
    return int(result) if integer else result


def _header(value):
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def _date(value):
    if not value:
        return None
    return date.fromisoformat(str(value)).isoformat()


def _json(raw):
    def invalid_constant(_value):
        raise ValueError("Non-finite JSON numbers are not supported")
    try:
        value = json.loads(raw.decode("utf-8-sig"), parse_constant=invalid_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Supply a valid UTF-8 JSON evidence file") from exc
    stack = [(value, 0)]
    visited = 0
    while stack:
        item, depth = stack.pop()
        visited += 1
        if visited > 150_000 or depth > 40:
            raise ValueError("JSON evidence nesting or element limit exceeded")
        if isinstance(item, dict):
            stack.extend((child, depth + 1) for child in item.values())
        elif isinstance(item, list):
            stack.extend((child, depth + 1) for child in item)
    if not isinstance(value, dict):
        raise ValueError("The evidence JSON root must be an object")
    return value


def _keyword_record(fields):
    keyword = _text(fields["keyword"], 512)
    if not keyword:
        raise ValueError("Missing keyword")
    row = {"keyword": keyword}
    for name in ("market", "language"):
        if name in fields:
            row[name] = _text(fields[name], 120) or None
    if "monthlysearches" in fields:
        raw = _text(fields["monthlysearches"], 80)
        if raw.endswith("%"):
            raise ValueError("Monthly searches must be a count or count range")
        bounds = re.fullmatch(r"(\d[\d,]*)\s*[-–—]\s*(\d[\d,]*)", raw)
        if bounds:
            low, high = (_number(value, integer=True, maximum=10**12) for value in bounds.groups())
            if low > high:
                raise ValueError("Reversed monthly search range")
            row["monthlySearches"] = f"{low}–{high}"
        else:
            row["monthlySearches"] = _number(raw, integer=True, maximum=10**12)
    if "adscompetition" in fields:
        label = _text(fields["adscompetition"], 40).lower()
        if label in ("", "-", "unknown", "n/a", "null"):
            label = None
        elif label not in ("low", "medium", "high"):
            raise ValueError("Unknown advertising competition label")
        row["adsCompetition"] = label
    for column, name in (
        ("adscompetitionindex", "adsCompetitionIndex"),
        ("keyworddifficulty", "keywordDifficulty"),
    ):
        if column in fields:
            row[name] = _number(fields[column], maximum=100)
    return row


def _backlink_url(value):
    url = _text(value)
    if not url:
        return None, None
    parts = urlsplit(url)
    if (
        parts.scheme not in ("http", "https") or not parts.hostname
        or parts.username is not None or parts.password is not None
        or "\\" in url or any(char.isspace() or ord(char) < 32 for char in url)
    ):
        raise ValueError("Supply an HTTP(S) URL without credentials")
    return url, parts.hostname.lower()


def _backlink_record(fields):
    source, host = _backlink_url(fields["sourceurl"])
    target, _ = _backlink_url(fields.get("targeturl"))
    if not source:
        raise ValueError("Missing source URL")
    row = {"sourceUrl": source, "sourceHost": host, "targetUrl": target}
    for column, name in (("anchortext", "anchorText"), ("rel", "rel")):
        if column in fields:
            row[name] = _text(fields[column]) or None
    for column, name in (("firstseen", "firstSeen"), ("lastseen", "lastSeen")):
        if column in fields:
            row[name] = _date(fields[column].strip())
    first, last = row.get("firstSeen"), row.get("lastSeen")
    if first and last and first > last:
        raise ValueError("Reversed backlink dates")
    return row


def _dfs_research(value, kind):
    """Read one saved, successful DataForSEO response without contacting it."""
    endpoint = (
        ["v3", "dataforseo_labs", "google", "keyword_overview", "live"]
        if kind == "keyword-research" else ["v3", "backlinks", "backlinks", "live"]
    )
    tasks = value.get("tasks")
    if value.get("status_code") != 20000 or not isinstance(tasks, list) or len(tasks) != 1:
        raise ValueError("Supply a successful single-task DataForSEO response")
    task = tasks[0]
    if not isinstance(task, dict) or task.get("path") != endpoint or task.get("status_code") != 20000:
        raise ValueError("The DataForSEO task does not match this evidence kind")
    results = task.get("result")
    if not isinstance(results, list) or len(results) != 1 or not isinstance(results[0], dict):
        raise ValueError("Supply one DataForSEO result group")
    result = results[0]
    items = result.get("items")
    if items is None and result.get("items_count") == 0:
        items = []
    if not isinstance(items, list) or len(items) > MAX_RESEARCH_ROWS:
        raise ValueError(f"Supply a DataForSEO response with at most {MAX_RESEARCH_ROWS} items")
    rows, rejected = [], 0
    for item in items:
        if not isinstance(item, dict):
            rejected += 1
            continue
        try:
            if kind == "keyword-research":
                info = item.get("keyword_info")
                properties = item.get("keyword_properties")
                info = {} if info is None else info
                properties = {} if properties is None else properties
                if not isinstance(info, dict) or not isinstance(properties, dict):
                    raise ValueError("Invalid keyword measurements")
                competition = _number(info.get("competition"), maximum=1)
                fields = {
                    "keyword": item.get("keyword"),
                    "monthlysearches": _text(info.get("search_volume")) or "",
                    "adscompetition": _text(info.get("competition_level")) or "",
                    "adscompetitionindex": round(competition * 100, 6) if competition is not None else None,
                    "keyworddifficulty": properties.get("keyword_difficulty"),
                    "market": item.get("location_code"),
                    "language": item.get("language_code"),
                }
                row = _keyword_record(fields)
            else:
                if item.get("type") != "backlink":
                    raise ValueError("Invalid backlink row")
                attributes = item.get("attributes")
                if attributes is not None and (
                    not isinstance(attributes, list) or any(not isinstance(value, str) for value in attributes)
                ):
                    raise ValueError("Invalid backlink attributes")
                fields = {
                    "sourceurl": item.get("url_from"), "targeturl": item.get("url_to"),
                    "anchortext": item.get("anchor"), "rel": " ".join(attributes or []),
                    "firstseen": (_text(item.get("first_seen"), 40) or "")[:10],
                    "lastseen": (_text(item.get("last_seen"), 40) or "")[:10],
                }
                row = _backlink_record(fields)
            rows.append(row)
        except ValueError:
            rejected += 1
    details = {
        "suppliedSource": "Saved DataForSEO response",
        "reportedTaskId": _text(task.get("id"), 100),
        "reportedEndpoint": "/".join(endpoint),
    }
    if kind == "keyword-research":
        details.update({
            "reportedLocationCode": _number(result.get("location_code"), integer=True, maximum=10**9),
            "reportedLanguageCode": _text(result.get("language_code"), 40),
            "adsCompetitionScale": "Supplied DataForSEO 0–1 paid competition value scaled to 0–100",
        })
    else:
        details["reportedTarget"] = _text(result.get("target"))
    return rows, rejected, len(items), details


def _csv_rows(raw, kind):
    try:
        stream = io.StringIO(raw.decode("utf-8-sig"), newline="")
    except UnicodeError as exc:
        raise ValueError("Supply a UTF-8 CSV export") from exc
    reader = csv.DictReader(stream)
    if not reader.fieldnames or len(reader.fieldnames) > 80:
        raise ValueError("Missing or excessive CSV columns")
    keys = [_header(key) for key in reader.fieldnames]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate normalized CSV columns")
    if kind == "keyword-research":
        if "keyword" not in keys or not set(keys).intersection(
            ("monthlysearches", "adscompetition", "adscompetitionindex", "keyworddifficulty")
        ):
            raise ValueError("Use a keyword research CSV with the documented metric headers")
        parse = _keyword_record
    elif kind == "backlinks":
        if "sourceurl" not in keys:
            raise ValueError("Use a backlink sample CSV with a source_url header")
        parse = _backlink_record
    elif kind == "gsc-ai":
        if any(key in keys for key in ("clicks", "ctr", "position", "averageposition", "query", "queries", "topqueries")):
            raise ValueError("This looks like a generic Web/query export; it cannot be labeled Google AI impressions")
        metrics = [("impressions", "impressions", True)]
        dimensions = ("toppages", "pages", "page", "url", "countries", "country", "devices", "device", "date", "dates")
    else:
        metrics = [(key, name, integer) for key, name, integer in (
            ("totalcitations", "citations", True), ("citations", "citations", True),
            ("citationcount", "citations", True), ("averagecitedpages", "averageCitedPages", False),
            ("citedpages", "citedPages", True), ("citationshare", "citationSharePercent", False)) if key in keys]
        dimensions = ("groundingquery", "groundingqueries", "query", "queries", "page", "pages", "url", "date", "dates", "topic", "intent")
        if len({name for _, name, _ in metrics}) != len(metrics):
            raise ValueError("Ambiguous duplicate citation metrics")
    if kind not in RESEARCH_KINDS:
        if not metrics or any(key not in keys for key, _, _ in metrics) or not any(key in keys for key in dimensions):
            raise ValueError("The CSV does not match the selected first-party evidence type")

        def parse(normalized):
            item = {key: _text(normalized[key]) for key in dimensions if key in normalized}
            item.update({name: _number(normalized[key], integer=integer, maximum=100 if name == "citationSharePercent" else None) for key, name, integer in metrics})
            if kind == "gsc-ai" and item.get("impressions") == 0:
                item["zeroMayRepresentUnavailable"] = True
            return item
    rows, rejected, input_count = [], 0, 0
    limit = MAX_RESEARCH_ROWS if kind in RESEARCH_KINDS else MAX_ROWS
    try:
        for row in reader:
            input_count += 1
            if input_count > limit:
                raise ValueError(f"CSV evidence exceeds {limit} rows")
            if None in row or any(value is None for value in row.values()):
                rejected += 1
                continue
            normalized = {_header(key): value for key, value in row.items()}
            try:
                rows.append(parse(normalized))
            except ValueError:
                rejected += 1
    except csv.Error as exc:
        raise ValueError("Invalid CSV evidence") from exc
    return rows, rejected, input_count


def _inspection(value):
    result = value.get("inspectionResult")
    if not isinstance(result, dict) or not isinstance(result.get("indexStatusResult"), dict):
        raise ValueError("Expected a Google URL Inspection index response")
    status = result["indexStatusResult"]
    fields = ("verdict", "coverageState", "robotsTxtState", "indexingState", "lastCrawlTime", "pageFetchState", "googleCanonical", "userCanonical", "crawledAs")
    row = {key: _text(status.get(key)) for key in fields}
    for key in ("sitemap", "referringUrls"):
        values = status.get(key, [])
        if not isinstance(values, list) or len(values) > 1000:
            raise ValueError("Invalid inspection URL list")
        row[key] = [_text(item) for item in values]
    return [row], {"inspectionLink": _text(result.get("inspectionResultLink")), "measurement": "indexed_version_only"}


def _lighthouse(value):
    report = value.get("lighthouseResult", value)
    if not isinstance(report, dict) or not isinstance(report.get("categories"), dict) or not isinstance(report.get("audits"), dict):
        raise ValueError("Expected Lighthouse JSON or a PageSpeed response containing lighthouseResult")
    rows = []
    for name in ("performance", "accessibility", "best-practices", "seo"):
        category = report["categories"].get(name)
        if not isinstance(category, dict):
            continue
        score = category.get("score")
        score = _number(score, maximum=1)
        rows.append({"metric": name, "value": score * 100 if score is not None else None, "unit": "Lighthouse category points", "measurement": "lab_diagnostic"})
    for name in ("largest-contentful-paint", "cumulative-layout-shift", "total-blocking-time", "first-contentful-paint", "speed-index"):
        audit = report["audits"].get(name)
        if not isinstance(audit, dict):
            continue
        rows.append({"metric": name, "value": _number(audit.get("numericValue")), "unit": _text(audit.get("numericUnit")), "measurement": "lab_diagnostic"})
    if not rows:
        raise ValueError("No supported Lighthouse measurements were supplied")
    settings = report.get("configSettings") or {}
    if not isinstance(settings, dict):
        raise ValueError("Invalid Lighthouse settings")
    return rows, {"requestedUrl": _text(report.get("requestedUrl")), "finalUrl": _text(report.get("finalDisplayedUrl", report.get("finalUrl"))), "fetchTime": _text(report.get("fetchTime")), "lighthouseVersion": _text(report.get("lighthouseVersion")), "formFactor": _text(settings.get("formFactor")), "measurement": "lab_diagnostic"}


def _crux(value):
    if isinstance(value.get("error"), dict):
        code = value["error"].get("code")
        if code != 404:
            raise ValueError("The supplied CrUX response contains a provider error")
        return [], {"availability": "unavailable", "unavailableReason": "The supplied CrUX response reports no matching record; this is not a failed performance score"}
    record = value.get("record")
    if not isinstance(record, dict) or not isinstance(record.get("key"), dict) or not isinstance(record.get("metrics"), dict):
        raise ValueError("Expected a Chrome UX Report queryRecord response")
    key = record["key"]
    if bool(key.get("origin")) == bool(key.get("url")):
        raise ValueError("CrUX evidence must identify exactly one origin or URL")
    rows = []
    for name in ("largest_contentful_paint", "interaction_to_next_paint", "cumulative_layout_shift", "first_contentful_paint", "experimental_time_to_first_byte"):
        metric = record["metrics"].get(name)
        if not isinstance(metric, dict):
            continue
        percentile = metric.get("percentiles") or {}
        if not isinstance(percentile, dict):
            raise ValueError("Invalid CrUX percentile data")
        rows.append({"metric": name, "p75": _number(percentile.get("p75")), "unit": "unitless" if name == "cumulative_layout_shift" else "ms", "measurement": "field_28_day_aggregate"})
    if not rows:
        raise ValueError("No supported CrUX metrics were supplied")
    period = record.get("collectionPeriod") or {}
    def period_date(part):
        item = period.get(part)
        if item is None:
            return None
        if not isinstance(item, dict):
            raise ValueError("Invalid CrUX collection period")
        return date(int(item["year"]), int(item["month"]), int(item["day"])).isoformat()
    return rows, {"sourceUrl": _text(key.get("url", key.get("origin"))), "granularity": "page" if key.get("url") else "origin", "formFactor": _text(key.get("formFactor")), "collectionStart": period_date("firstDate"), "collectionEnd": period_date("lastDate"), "measurement": "field_28_day_aggregate"}


def import_evidence(kind, source, *, property_url=None, start=None, end=None, source_timezone=None, aggregation="unknown", source_label=None, synthetic=False):
    """Return a normalized local evidence package, preserving unavailable values.

    Caller metadata remains explicitly owner supplied. It does not establish that
    an export was obtained from the provider or describes the selected property.
    """
    if kind not in KINDS:
        raise ValueError("Unsupported evidence kind")
    path = Path(source)
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("Supply an evidence file of at most 10 MiB")
    raw = path.read_bytes()
    if len(raw) > MAX_BYTES:
        raise ValueError("Evidence file exceeds 10 MiB")
    start, end = _date(start), _date(end)
    if start and end and start > end:
        raise ValueError("The evidence date range is reversed")
    if property_url:
        property_url = _text(property_url)
        if not property_url.startswith("sc-domain:"):
            parts = urlsplit(property_url)
            if parts.scheme not in ("https", "http") or not parts.hostname or parts.username or parts.password:
                raise ValueError("Supply a property URL without credentials")
    metadata = {"property": property_url, "startDate": start, "endDate": end, "timezone": _text(source_timezone) or ("America/Los_Angeles" if kind == "gsc-ai" else None), "aggregation": _text(aggregation), "verifiedWithProvider": False}
    rejected = 0
    if source_label:
        metadata["suppliedSource"] = _text(source_label, 200)
    if kind in RESEARCH_KINDS and path.suffix.casefold() == ".json":
        rows, rejected, input_count, details = _dfs_research(_json(raw), kind)
        metadata.update(details)
        if source_label:
            metadata["suppliedSource"] = _text(source_label, 200)
    elif kind in ("gsc-ai", "bing-ai", *RESEARCH_KINDS):
        rows, rejected, input_count = _csv_rows(raw, kind)
    else:
        value = _json(raw)
        rows, details = {"url-inspection": _inspection, "lighthouse": _lighthouse, "crux": _crux}[kind](value)
        metadata.update(details)
        input_count = len(rows)
    limits = ["Owner-supplied file; authenticity, property access, filters and completeness were not independently verified", "No network, Brandilite account, provider credential or backend was used"]
    if kind == "gsc-ai":
        limits += ["Combined Google generative AI impressions; no original prompts, clicks, separate AIO/AI Mode split or API support is inferred", "Chart/property and page-table aggregates must not be added together; only the supplied view is retained", "Google exports encode some unavailable values as zero; imported zeros are flagged as potentially ambiguous", "Report rows can be limited; an absent row is not proof of zero impressions"]
    elif kind == "bing-ai":
        limits += ["Sampled Microsoft/Copilot/Bing/selected-partner citation data, not an exhaustive answer log or ChatGPT-wide measurement", "Grounding queries are retrieval phrases, not necessarily user prompts", "Citation Share is a query-specific provider percentage, not rankings, quality, traffic share or named competitor data", "Do not sum average cited pages or citation shares across rows"]
    elif kind == "url-inspection":
        limits += ["Google's indexed-version evidence; not a live URL test, indexing request, ranking or AI citation result"]
    elif kind == "lighthouse":
        limits += ["Lab diagnostics under the supplied run settings; category scores are not real-user Core Web Vitals, AI visibility or rankings", "Different Lighthouse versions, devices and throttling settings limit comparisons"]
    elif kind == "keyword-research":
        limits += [
            "Monthly search values are source estimates for the supplied market, language and period. Ranges remain ranges. Blank metrics are unavailable.",
            "Advertising competition and organic keyword difficulty are different metrics. Compare across matching sources and scope only.",
            "Do not sum repeated keyword rows or interpret absent rows as zero demand. These values do not measure AI answer visibility.",
        ]
    elif kind == "backlinks":
        known_pairs = {(row["sourceUrl"], row["targetUrl"]) for row in rows if row["targetUrl"]}
        metadata.update({
            "uniqueSuppliedSourceHosts": len({row["sourceHost"] for row in rows}),
            "uniqueSuppliedSourceTargetPairs": len(known_pairs),
            "rowsWithoutTargetUrl": sum(row["targetUrl"] is None for row in rows),
        })
        limits += [
            "Coverage is limited to the supplied rows. Source hosts retain subdomains; counts are not complete referring-domain or backlink totals.",
            "Source-only rows have an unavailable target. A blank link attribute or date implies no observation.",
            "Links were not fetched or revalidated. This sample does not establish current link status, rankings, authority or AI citation.",
        ]
    else:
        limits += ["Field metrics describe the supplied collection window and page/origin granularity, not a live lab run", "CrUX coverage requires sufficient eligible users; missing data is unavailable, not zero or poor performance"]
    unknown = sum(any(value is None for value in row.values()) for row in rows)
    return {"schema": SCHEMA, "kind": kind, "label": LABELS[kind], "method": "owner_supplied_file", "importedAt": datetime.now(timezone.utc).isoformat(), "synthetic": bool(synthetic), "source": {"fileName": path.name, "bytes": len(raw), "sha256": sha256(raw).hexdigest()}, "metadata": metadata, "rows": rows, "coverage": {"status": "unavailable" if metadata.get("availability") == "unavailable" or not rows else "partial" if rejected or unknown else "supplied_rows_only", "inputRows": input_count, "importedRows": len(rows), "rejectedRows": rejected, "rowsWithUnknownValues": unknown, "completeProviderCoverage": False, "limitations": limits}, "privacy": {"operatorRequests": 0, "telemetry": False, "paidProviders": False, "network": False, "storage": "local_only"}, "reference": REFERENCES[kind]}


def validate_evidence(value):
    """Accept only our normalized file shape before adding it to an audit report."""
    if not isinstance(value, dict) or value.get("schema") != SCHEMA or value.get("kind") not in KINDS or not isinstance(value.get("rows"), list) or len(value["rows"]) > MAX_ROWS or not isinstance(value.get("metadata"), dict) or not isinstance(value.get("coverage"), dict) or not isinstance(value.get("source"), dict) or not isinstance(value.get("synthetic"), bool):
        raise ValueError("Supply a normalized brandilite.evidence.v1 file")
    if value.get("label") != LABELS[value["kind"]] or not re.fullmatch(r"[0-9a-f]{64}", str(value["source"].get("sha256", ""))) or not all(isinstance(row, dict) and len(row) <= 40 for row in value["rows"]):
        raise ValueError("Invalid normalized evidence metadata or rows")
    if value["kind"] in RESEARCH_KINDS and len(value["rows"]) > MAX_RESEARCH_ROWS:
        raise ValueError(f"Research evidence exceeds {MAX_RESEARCH_ROWS} rows")
    if value.get("method") != "owner_supplied_file" or value["metadata"].get("verifiedWithProvider") is not False or value["coverage"].get("completeProviderCoverage") is not False:
        raise ValueError("Imported evidence cannot claim provider verification or complete coverage")
    if value["coverage"].get("importedRows") != len(value["rows"]) or not isinstance(value["coverage"].get("inputRows"), int) or not isinstance(value["coverage"].get("rejectedRows"), int) or value["coverage"]["rejectedRows"] < 0 or value["coverage"]["inputRows"] < len(value["rows"]) + value["coverage"]["rejectedRows"]:
        raise ValueError("Imported evidence row counts are inconsistent")
    if not isinstance(value["coverage"].get("limitations"), list) or len(value["coverage"]["limitations"]) > 100 or not all(isinstance(item, str) and len(item) <= MAX_CELL for item in value["coverage"]["limitations"]):
        raise ValueError("Invalid evidence limitations")
    if value.get("privacy") != {"operatorRequests": 0, "telemetry": False, "paidProviders": False, "network": False, "storage": "local_only"}:
        raise ValueError("Imported evidence has an incompatible privacy contract")
    return value


def load_evidence(path):
    source = Path(path)
    if source.stat().st_size > MAX_BYTES:
        raise ValueError("Normalized evidence exceeds 10 MiB")
    return validate_evidence(_json(source.read_bytes()))


def write_evidence(value, output):
    """Write normalized evidence plus escaped standalone branded local reports."""
    from .audit import new_audit
    from .reporting import write_reports
    serialized = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if value["kind"] in RESEARCH_KINDS and len(serialized.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Normalized research evidence exceeds 10 MiB; supply a smaller sample")
    folder = Path(output)
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / "evidence.json"
    file.write_text(serialized, encoding="utf-8", newline="\n")
    csv_file = folder / "evidence.csv"
    from .reporting import _csv_cell
    keys = sorted({key for row in value["rows"] for key in row})
    with csv_file.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(keys)
        for row in value["rows"]:
            writer.writerow(_csv_cell(json.dumps(row[key], ensure_ascii=False) if isinstance(row.get(key), (dict, list)) else row.get(key, "") if row.get(key) is not None else "Unavailable") for key in keys)
    base = value["metadata"].get("property") or value["metadata"].get("sourceUrl") or value["metadata"].get("requestedUrl") or "https://offline.example/"
    if str(base).startswith("sc-domain:"):
        base = "https://" + base.removeprefix("sc-domain:") + "/"
    audit = new_audit(base, "offline_import", value["synthetic"])
    audit["externalEvidence"] = [value]
    audit["coverage"]["limitations"] = ["Evidence-file report only; no website crawl was performed"]
    return [file, csv_file, *write_reports(audit, folder)]
