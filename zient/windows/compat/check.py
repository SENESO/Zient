#!/usr/bin/env python3
"""Check the Windows compatibility database.

What it enforces, in the order it matters:

1. A rating is not written by hand. It is computed from the runs in the file,
   and a file whose rating disagrees with its own runs is rejected.
2. A run has to leave evidence: a log that exists and has something in it, and
   for a pass, a screenshot of the program actually running.
3. A run has to name the machine and the package: the Zient commit, the Wine
   version, the sha256 of the package that was installed, the session type, the
   GPU and its driver. A result nobody can reproduce is not a result.
4. A rating measured on one runtime version does not carry to another. If the
   latest run was made on a different version than the entry claims, the rating
   must be `unknown` until there is a run on the claimed version.
5. Every check a run claims is from the fixed vocabulary in schema/checks.json,
   and a pass always includes install and launch.

Usage:
    check.py [--root DIR] [--verbose]

Exit status is 0 when every entry can be published, 1 when any cannot.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

ID_RE = re.compile(r"^(steam:[0-9]{1,10}|exe:[0-9a-f]{64})$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
RUN_ID_RE = re.compile(r"^[0-9A-Za-z._-]{4,64}$")
COMMIT_RE = re.compile(r"^([0-9a-f]{7,40}|unbuilt)$")
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
MIN_LOG_BYTES = 200
MIN_SCREENSHOT_BYTES = 10 * 1024


class Problems:
    def __init__(self) -> None:
        self.items: list[str] = []

    def add(self, where: str, message: str) -> None:
        self.items.append(f"{where}: {message}")

    def __bool__(self) -> bool:
        return bool(self.items)


def slug_for(entry_id: str) -> str | None:
    if entry_id.startswith("steam:"):
        return "steam-" + entry_id.split(":", 1)[1]
    if entry_id.startswith("exe:"):
        return "exe-" + entry_id.split(":", 1)[1][:12]
    return None


def derived_rating(entry: dict) -> str:
    """The rating the runs support, whatever the file says."""
    runs = entry.get("runs") or []
    if not runs:
        return "unknown"
    latest = sorted(runs, key=lambda run: (run.get("date", ""), run.get("id", "")))[-1]
    result = latest.get("result")
    if result == "pass":
        return "works-with-caveats" if entry.get("caveats") else "works"
    if result == "partial":
        return "works-with-caveats"
    return "broken"


def check_evidence(path_value: str, where: str, root: Path, problems: Problems, *, screenshot: bool) -> bool:
    if not path_value:
        problems.add(where, "no evidence path")
        return False
    candidate = Path(path_value)
    if candidate.is_absolute():
        problems.add(where, f"evidence path {path_value} is absolute; it must be relative to the entry directory")
        return False
    if ".." in candidate.parts:
        problems.add(where, f"evidence path {path_value} climbs out of the repository")
        return False
    full = root / candidate
    if not full.is_file():
        problems.add(where, f"evidence file {path_value} does not exist")
        return False
    size = full.stat().st_size
    if screenshot:
        with full.open("rb") as handle:
            magic = handle.read(8)
        if magic != PNG_MAGIC:
            problems.add(where, f"{path_value} is not a PNG")
            return False
        if size < MIN_SCREENSHOT_BYTES:
            problems.add(where, f"{path_value} is {size} bytes, too small to be a screenshot of a program")
            return False
    else:
        if size < MIN_LOG_BYTES:
            problems.add(where, f"{path_value} is {size} bytes, which is not a log of a run")
            return False
    return True


def check_run(run: dict, where: str, root: Path, vocab: set[str], problems: Problems) -> None:
    for key in ("id", "date", "result", "checks", "command", "environment", "evidence", "tester"):
        if key not in run:
            problems.add(where, f"run has no {key}")
            return

    if not RUN_ID_RE.match(str(run["id"])):
        problems.add(where, f"run id {run['id']!r} is not a short name of letters, digits, dot, dash or underscore")
    if not DATE_RE.match(str(run["date"])):
        problems.add(where, f"run date {run['date']!r} is not yyyy-mm-dd")
    if run["result"] not in ("pass", "partial", "fail"):
        problems.add(where, f"result {run['result']!r} is not pass, partial or fail")

    checks = run.get("checks") or []
    if not isinstance(checks, list) or not checks:
        problems.add(where, "a run with no checks recorded proves nothing")
    else:
        unknown = [c for c in checks if c not in vocab]
        if unknown:
            problems.add(where, f"checks {unknown} are not in schema/checks.json")
        if run["result"] == "pass":
            for required in ("install", "launch"):
                if required not in checks:
                    problems.add(where, f"a pass must include the {required!r} check")

    if not str(run.get("command") or "").strip():
        problems.add(where, "no command; the run cannot be repeated")
    if not str(run.get("tester") or "").strip():
        problems.add(where, "no tester")

    env = run.get("environment") or {}
    for key in ("zient_commit", "wine_version", "wine_deb_sha256", "session", "gpu", "driver"):
        if not str(env.get(key) or "").strip():
            problems.add(where, f"environment has no {key}")
    if env.get("zient_commit") and not COMMIT_RE.match(str(env["zient_commit"])):
        problems.add(where, "zient_commit is neither a git commit nor 'unbuilt'")
    if env.get("wine_deb_sha256") and not SHA256_RE.match(str(env["wine_deb_sha256"])):
        problems.add(where, "wine_deb_sha256 is not a sha256")
    if env.get("session") and env["session"] not in ("wayland", "x11"):
        problems.add(where, f"session {env['session']!r} is not wayland or x11")

    evidence = run.get("evidence") or {}
    check_evidence(str(evidence.get("log") or ""), where, root, problems, screenshot=False)
    if run["result"] == "pass":
        check_evidence(str(evidence.get("screenshot") or ""), where, root, problems, screenshot=True)


def check_entry(path: Path, root: Path, vocab: set[str], problems: Problems, verbose: bool) -> dict | None:
    where = str(path.relative_to(root))
    try:
        entry = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        problems.add(where, f"not valid JSON: {exc}")
        return None

    try:
        import jsonschema  # type: ignore
    except ImportError:
        jsonschema = None
    if jsonschema is not None:
        schema = json.loads((HERE / "schema" / "entry.schema.json").read_text())
        try:
            jsonschema.validate(entry, schema)
        except jsonschema.ValidationError as exc:
            problems.add(where, f"does not match schema/entry.schema.json: {exc.message}")
            return None

    entry_id = str(entry.get("id") or "")
    if not ID_RE.match(entry_id):
        problems.add(where, f"id {entry_id!r} is not steam:<appid> or exe:<sha256>")
        return None
    expected_name = slug_for(entry_id) + ".json"
    if path.name != expected_name:
        problems.add(where, f"file name should be {expected_name} for id {entry_id}")

    runtime = entry.get("runtime") or {}
    if runtime.get("engine") not in ("wine", "proton"):
        problems.add(where, "runtime.engine is not wine or proton")
    if not str(runtime.get("version") or "").strip():
        problems.add(where, "runtime.version is empty")

    if entry.get("rating") not in ("works", "works-with-caveats", "broken", "unknown"):
        problems.add(where, f"rating {entry.get('rating')!r} is not one of the four")
        return None

    runs = entry.get("runs") or []
    seen: set[str] = set()
    for run in runs:
        run_id = str(run.get("id") or "")
        if run_id in seen:
            problems.add(where, f"two runs with id {run_id}")
        seen.add(run_id)
        check_run(run, f"{where} run {run_id or '?'}", root, vocab, problems)

    supported = derived_rating(entry)
    if entry.get("rating") != supported:
        problems.add(where, f"rating says {entry.get('rating')!r} but the runs support {supported!r}")

    if runs:
        latest = sorted(runs, key=lambda run: (run.get("date", ""), run.get("id", "")))[-1]
        measured_on = str((latest.get("environment") or {}).get("wine_version") or "")
        claimed = str(runtime.get("version") or "")
        if measured_on and claimed and measured_on != claimed and entry.get("rating") != "unknown":
            problems.add(
                where,
                f"the latest run was made on Wine {measured_on} and the entry claims {claimed}; "
                f"the rating must be 'unknown' until there is a run on {claimed}",
            )

    if verbose:
        print(f"  {where}: {entry.get('name')} -> {entry.get('rating')} ({len(runs)} runs)")
    return entry


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the Windows compatibility database.")
    parser.add_argument("--root", default=str(HERE), help="directory holding entries/ and evidence/ (default: this directory)")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    vocab = {item["id"] for item in json.loads((HERE / "schema" / "checks.json").read_text())["checks"]}
    entries_dir = root / "entries"

    problems = Problems()
    if not entries_dir.is_dir():
        problems.add(str(entries_dir), "no entries directory")
        paths: list[Path] = []
    else:
        paths = sorted(p for p in entries_dir.glob("*.json"))

    seen_ids: dict[str, str] = {}
    for path in paths:
        entry = check_entry(path, root, vocab, problems, args.verbose)
        if entry is None:
            continue
        entry_id = entry["id"]
        if entry_id in seen_ids:
            problems.add(str(path.relative_to(root)), f"id {entry_id} is also in {seen_ids[entry_id]}")
        seen_ids[entry_id] = str(path.relative_to(root))

    for problem in problems.items:
        print(f"error: {problem}", file=sys.stderr)

    if problems:
        print(f"checked {len(paths)} entries: {len(problems.items)} problems", file=sys.stderr)
        return 1

    print(f"checked {len(paths)} entries, no problems")
    if not paths:
        print("(an empty database is a valid database: nothing is published that has not been run)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
