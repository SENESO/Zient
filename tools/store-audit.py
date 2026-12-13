#!/usr/bin/env python3
"""Check the store's catalogue against the promises the store makes.

The store's first promise is that anything the image does not carry has a way
to install from here. That promise is only worth something if a machine checks
it, so this does: every app has a route or a written reason it has not, every
blocked app says why, every section has enough in it to be worth opening, and
no app carries a rating nobody gave it.

    tools/store-audit.py            report, exit 1 on a failure
    tools/store-audit.py --json     the same as data

This is deliberately not part of tests/run.sh. A thin section is a real
finding, not a reason to stop every other test from running, and the sections
are filled over time. The tests in tests/test_store_audit.py check the rules
themselves against catalogues written for the purpose.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"

# A section with fewer than this many apps is not worth a place in the store.
SECTION_FLOOR = 8
# A reason shorter than this is a placeholder, not an explanation.
REASON_FLOOR = 20


def load(path=CATALOG):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def audit(catalog, floor=SECTION_FLOOR, reason_floor=REASON_FLOOR):
    """Every finding, as dicts: rule, severity (fail or warn), subject, detail."""
    findings = []
    sections = [section["id"] for section in catalog.get("sections", [])]
    apps = catalog.get("apps", [])

    seen = set()
    for app in apps:
        if app["id"] in seen:
            findings.append({"rule": "unique-id", "severity": "fail", "subject": app["id"],
                             "detail": "two apps share this id"})
        seen.add(app["id"])

    for app in apps:
        app_id = app["id"]
        blocked = (app.get("blocked") or "").strip()
        routes = sorted(app.get("install") or {})
        if app.get("section") not in sections:
            findings.append({"rule": "known-section", "severity": "fail", "subject": app_id,
                             "detail": "section %r is not one of the eight" % app.get("section")})
        if not routes and not blocked:
            findings.append({"rule": "has-a-route", "severity": "fail", "subject": app_id,
                             "detail": "no install route and no reason it has none"})
        if blocked and len(blocked) < reason_floor:
            findings.append({"rule": "blocked-says-why", "severity": "fail", "subject": app_id,
                             "detail": "blocked with no usable reason"})
        if not app.get("size_bytes") and not (app.get("size_unknown_reason") or "").strip():
            findings.append({"rule": "size-or-reason", "severity": "warn", "subject": app_id,
                             "detail": "no size and no reason it is unknown"})
        if app.get("rating") is not None and not app.get("rating_count"):
            findings.append({"rule": "no-invented-rating", "severity": "fail", "subject": app_id,
                             "detail": "a rating with nobody behind it"})

    for section in sections:
        count = sum(1 for app in apps if app.get("section") == section)
        if count < floor:
            findings.append({"rule": "section-is-worth-opening", "severity": "fail",
                             "subject": section,
                             "detail": "%d apps, the floor is %d" % (count, floor)})
    return findings


def counts(catalog):
    tally = {}
    for app in catalog.get("apps", []):
        tally[app.get("section")] = tally.get(app.get("section"), 0) + 1
    return tally


def render(findings, catalog):
    tally = counts(catalog)
    lines = ["%d apps across %d sections" % (len(catalog.get("apps", [])),
                                             len(catalog.get("sections", [])))]
    for section in catalog.get("sections", []):
        lines.append("  %-14s %2d" % (section["id"], tally.get(section["id"], 0)))
    failures = [finding for finding in findings if finding["severity"] == "fail"]
    warnings = [finding for finding in findings if finding["severity"] == "warn"]
    lines.append("")
    lines.append("%d failures, %d warnings" % (len(failures), len(warnings)))
    for finding in findings:
        lines.append("  %-5s %-24s %-18s %s" % (finding["severity"].upper(), finding["rule"],
                                                 finding["subject"], finding["detail"]))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="store-audit", description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--catalog", default=str(CATALOG))
    args = parser.parse_args(argv)
    catalog = load(args.catalog)
    findings = audit(catalog)
    if args.json:
        print(json.dumps({"findings": findings, "counts": counts(catalog)}, ensure_ascii=False, indent=1))
    else:
        print(render(findings, catalog))
    return 1 if any(finding["severity"] == "fail" for finding in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
