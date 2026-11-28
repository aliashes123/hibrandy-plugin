"""Run with python -m brandilite_audit. No dependency installation is required."""

import argparse
import json
from pathlib import Path
import sys

from . import SCHEMA_VERSION, __version__
from .audit import MAX_PAGES, crawl, import_offline, load_audit
from .network import FetchError
from .reporting import compare, write_comparison, write_reports
from .imports import KINDS, import_evidence, load_evidence, write_evidence


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m brandilite_audit", description="Local public-site and offline SEO evidence checks. No Brandilite account, telemetry or paid APIs.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("capabilities", help="Print the machine-readable capability and privacy contract")
    live = commands.add_parser("crawl", help="Fetch a bounded exact-origin public website from this machine")
    live.add_argument("url")
    live.add_argument("--output", required=True)
    live.add_argument("--max-pages", type=int, default=100)
    offline = commands.add_parser("analyze", help="Analyze HTML files or reanalyze an audit JSON; never uses the network")
    offline.add_argument("--input", required=True)
    offline.add_argument("--output", required=True)
    offline.add_argument("--base-url", default="https://offline.example/")
    offline.add_argument("--robots")
    offline.add_argument("--sitemap", action="append", default=[])
    offline.add_argument("--gsc")
    offline.add_argument("--evidence", action="append", default=[], help="Attach a normalized local evidence.json; repeat for separate sources")
    offline.add_argument("--brand", default="")
    offline.add_argument("--synthetic", action="store_true", help="Label invented demonstration evidence")
    report = commands.add_parser("report", help="Export an audit as self-contained HTML, Markdown, JSON and CSV")
    report.add_argument("--input", required=True)
    report.add_argument("--output", required=True)
    report.add_argument("--format", choices=["all", "html", "markdown", "json", "csv"], default="all")
    change = commands.add_parser("compare", help="Compare evidence findings and flag incompatible coverage/methods")
    change.add_argument("--before", required=True)
    change.add_argument("--after", required=True)
    change.add_argument("--output", required=True)
    evidence = commands.add_parser("import-evidence", help="Parse supplied CSV/JSON evidence without contacting a service")
    evidence.add_argument("--kind", required=True, choices=KINDS)
    evidence.add_argument("--input", required=True)
    evidence.add_argument("--output", required=True)
    evidence.add_argument("--property", dest="property_url")
    evidence.add_argument("--start")
    evidence.add_argument("--end")
    evidence.add_argument("--timezone", dest="source_timezone")
    evidence.add_argument("--aggregation", default="unknown")
    evidence.add_argument("--source-label", help="Owner-supplied export source or collection method")
    evidence.add_argument("--synthetic", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "capabilities":
            result = {"name": "Brandilite Audit", "version": __version__, "schema": SCHEMA_VERSION,
                      "commands": ["capabilities", "crawl", "analyze", "report", "compare", "import-evidence"],
                      "defaultPageLimit": 100, "maximumPageLimit": MAX_PAGES,
                      "dependencies": "Python 3.11+ standard library only", "telemetry": False,
                      "operatorRequests": 0, "paidProviders": False, "accountRequired": False,
                      "offlineCommands": ["capabilities", "analyze", "report", "compare", "import-evidence"],
                      "suppliedEvidenceKinds": list(KINDS),
                      "network": "crawl only: direct pinned public-IP HTTP, exact origin, robots/path policy",
                      "aiAnswerMeasurement": False, "javascriptRendering": False}
        elif args.command == "crawl":
            value = crawl(args.url, args.output, args.max_pages)
            result = {"audit": str(Path(args.output).resolve() / "audit.json"), "coverage": value["coverage"], "findings": len(value["findings"])}
        elif args.command == "analyze":
            value = import_offline(args.input, args.output, args.base_url, robots=args.robots,
                                   sitemaps=args.sitemap, gsc=args.gsc, brand=args.brand, synthetic=args.synthetic,
                                   external_evidence=[load_evidence(path) for path in args.evidence])
            result = {"audit": str(Path(args.output).resolve() / "audit.json"), "coverage": value["coverage"], "findings": len(value["findings"])}
        elif args.command == "report":
            files = write_reports(load_audit(args.input), args.output, args.format)
            result = {"reports": [str(path.resolve()) for path in files], "pdf": "Use local browser Print / Save as PDF on report.html"}
        elif args.command == "import-evidence":
            value = import_evidence(args.kind, args.input, property_url=args.property_url, start=args.start, end=args.end,
                                    source_timezone=args.source_timezone, aggregation=args.aggregation,
                                    source_label=args.source_label, synthetic=args.synthetic)
            files = write_evidence(value, args.output)
            result = {"evidence": str((Path(args.output) / "evidence.json").resolve()), "coverage": value["coverage"],
                      "reports": [str(path.resolve()) for path in files]}
        else:
            result = compare(load_audit(args.before), load_audit(args.after))
            write_comparison(result, args.output)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        print(json.dumps({"error": {"code": "AUDIT_INPUT_OR_COLLECTION_ERROR", "message": str(exc)}}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
