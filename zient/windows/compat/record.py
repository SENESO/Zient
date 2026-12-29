#!/usr/bin/env python3
"""Record one run of a Windows program, in the shape the database checks.

    sudo record.py --exe /path/to/program.exe --name "Notepad++" \
        --result pass --checks install,launch,menu,input \
        --tester "whoever ran it" --log /tmp/zient-run.log --screenshot /tmp/shot.png

What it does, in order:

  1. hashes the program, which is how the database names it;
  2. reads what it can from the machine - the Zient commit, the Wine version and
     package hash, the session type, the GPU and its driver - and says what it
     read, so a wrong guess is visible before it is written;
  3. copies the log and the screenshot into evidence/<run-id>/ beside the entry;
  4. writes entries/exe-<hash>.json, adding the run to the entry if one exists;
  5. runs check.py over the result and refuses to keep an entry that fails.

Step 5 is the point: the entry is written to a temporary directory, checked, and
only moved into place when the checker accepts it. A run that cannot be published
leaves nothing behind, so nobody can commit a rating the database would refuse.

Nothing here decides whether the program works. That is the person's judgement,
recorded as checks: install, launch, menu, input, audio, video, save, multiplayer,
exit-clean (schema/checks.json has the full list and what each one asks).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
WINE_ROOT = Path("/opt/zient/wine")


def say(message: str) -> None:
    print(f"record: {message}", file=sys.stderr)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(*command: str) -> str:
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def detected_environment(args) -> dict:
    """What the machine says about itself, and what the person said."""
    env = {}
    commit = args.zient_commit or run("git", "-C", str(Path(__file__).resolve().parents[3]), "rev-parse", "--short", "HEAD")
    env["zient_commit"] = commit or "unbuilt"

    version = args.wine_version
    if not version:
        try:
            version = (WINE_ROOT / "default").read_text().strip()
        except OSError:
            version = ""
    env["wine_version"] = version or "unknown"

    env["wine_deb_sha256"] = args.wine_deb_sha256 or ""

    session = "wayland" if os.environ.get("WAYLAND_DISPLAY") else ("x11" if os.environ.get("DISPLAY") else "")
    env["session"] = args.session or session

    gpu = args.gpu
    if not gpu:
        out = run("sh", "-c", "lspci -nn 2>/dev/null | grep -Ei 'vga|3d|display' | head -1")
        gpu = out or "unknown"
    env["gpu"] = gpu

    driver = args.driver
    if not driver:
        out = run("sh", "-c", "glxinfo -B 2>/dev/null | grep -Ei 'OpenGL renderer|OpenGL version' | tr '\\n' ' '")
        driver = out.strip() or "unknown"
    env["driver"] = driver
    return env


def copy_evidence(source: Path, destination_dir: Path, name: str) -> str:
    destination_dir.mkdir(parents=True, exist_ok=True)
    target = destination_dir / name
    shutil.copyfile(source, target)
    return str(target)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Record one run of a Windows program.")
    parser.add_argument("--exe", required=True, type=Path, help="the program that was run")
    parser.add_argument("--name", required=True, help="what to call it")
    parser.add_argument("--publisher", default="unknown")
    parser.add_argument("--kind", default="program", choices=["program", "game"])
    parser.add_argument("--result", required=True, choices=["pass", "partial", "fail"])
    parser.add_argument("--checks", required=True, help="comma-separated, from schema/checks.json")
    parser.add_argument("--command", dest="command_line", required=True, help="the exact command that ran it")
    parser.add_argument("--tester", required=True)
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--runtime", default="wine", choices=["wine", "proton"])
    parser.add_argument("--runtime-version", default="")
    parser.add_argument("--caveat", action="append", default=[], help="id:text:severity, repeatable")
    parser.add_argument("--zient-commit", default="")
    parser.add_argument("--wine-version", default="")
    parser.add_argument("--wine-deb-sha256", default="")
    parser.add_argument("--session", default="", choices=["", "wayland", "x11"])
    parser.add_argument("--gpu", default="")
    parser.add_argument("--driver", default="")
    parser.add_argument("--root", default=str(HERE), help="the database directory (default: this one)")
    parser.add_argument("--dry-run", action="store_true", help="print the entry, write nothing")
    args = parser.parse_args(argv)

    if not args.exe.is_file():
        say(f"no such program: {args.exe}")
        return 2
    if not args.log.is_file():
        say(f"no such log: {args.log}")
        return 2
    if args.result == "pass" and (args.screenshot is None or not args.screenshot.is_file()):
        say("a pass needs a screenshot of the program running; --screenshot was not given or is not a file")
        return 2

    digest = sha256_of(args.exe)
    entry_id = f"exe:{digest}"
    slug = f"exe-{digest[:12]}"
    runtime_version = args.runtime_version
    if not runtime_version:
        if args.runtime == "proton":
            # A game runs on the Proton this system pins, so say that rather than
            # leaving the field empty; the launcher's drift check compares it.
            try:
                pins = json.loads((HERE.parent / "proton" / "version.json").read_text())
                runtime_version = str(pins.get("proton_version") or "")
            except (OSError, ValueError):
                runtime_version = ""
        elif (WINE_ROOT / "default").exists():
            runtime_version = (WINE_ROOT / "default").read_text().strip()
        else:
            runtime_version = args.wine_version
    runtime_version = runtime_version or "unknown"
    run_id = args.command_line.split()[0] if args.command_line.split() else "run"
    run_id = re.sub(r"[^0-9A-Za-z._-]", "-", Path(run_id).name)[:24] or "run"
    today = date.today().isoformat()
    run_id = f"{today}-{run_id}"

    environment = detected_environment(args)
    if args.runtime == "proton":
        # The checker compares the entry's runtime version with what the run was
        # measured on. For a game that is the Proton build, not the Wine under it:
        # the game ran on Proton, and that is the version a result is about.
        environment["wine_version"] = runtime_version
    say("this is what the machine says about itself; --gpu, --driver, --session, "
        "--wine-version and --wine-deb-sha256 override any of it:")
    for key, value in environment.items():
        print(f"  {key}: {value or '(nothing)'}", file=sys.stderr)

    caveats = []
    for item in args.caveat:
        parts = item.split(":", 2)
        if len(parts) != 3 or parts[2] not in ("minor", "major"):
            say(f"--caveat wants id:text:severity with severity minor or major, not {item!r}")
            return 2
        caveats.append({"id": parts[0], "text": parts[1], "severity": parts[2]})

    entry_path = Path(args.root) / "entries" / f"{slug}.json"
    if entry_path.exists():
        entry = json.loads(entry_path.read_text())
    else:
        entry = {
            "schema_version": 1,
            "id": entry_id,
            "name": args.name,
            "publisher": args.publisher,
            "kind": args.kind,
            "source": {"type": "vendor", "url": "", "sha256": digest},
            "runtime": {"engine": args.runtime, "version": runtime_version},
            "rating": "unknown",
            "caveats": caveats,
            "runs": [],
        }
    entry["caveats"] = caveats or entry.get("caveats") or []

    # An entry's runtime is a decision about the program, not about this run. A
    # run on a different engine does not silently rewrite it; that would change
    # what every earlier run was measured against.
    if (entry.get("runtime") or {}).get("engine") != args.runtime:
        say(f"this entry is recorded for the {entry['runtime']['engine']} runtime and this run "
            f"was on {args.runtime}; a different engine needs its own entry, not an edit to this one")
        return 2

    evidence_dir = Path(args.root) / "evidence" / run_id
    log_relative = f"evidence/{run_id}/{args.log.name}"
    shot_relative = f"evidence/{run_id}/{args.screenshot.name}" if args.screenshot else ""

    new_run = {
        "id": run_id,
        "date": today,
        "result": args.result,
        "checks": [c.strip() for c in args.checks.split(",") if c.strip()],
        "command": args.command_line,
        "tester": args.tester,
        "environment": environment,
        "evidence": {"log": log_relative},
    }
    if shot_relative:
        new_run["evidence"]["screenshot"] = shot_relative
    entry["runs"] = [r for r in entry.get("runs", []) if r.get("id") != run_id] + [new_run]

    # The rating is the runs' to say, not the file's.
    latest = sorted(entry["runs"], key=lambda r: (r.get("date", ""), r.get("id", "")))[-1]
    if latest["result"] == "pass":
        entry["rating"] = "works-with-caveats" if entry.get("caveats") else "works"
    elif latest["result"] == "partial":
        entry["rating"] = "works-with-caveats"
    else:
        entry["rating"] = "broken"

    if args.dry_run:
        print(json.dumps(entry, indent=2))
        return 0

    # Write into a scratch copy of the database, check it, and only then keep it.
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp) / "db"
        (scratch / "entries").mkdir(parents=True)
        (scratch / "evidence").mkdir(parents=True)
        copy_evidence(args.log, scratch / "evidence" / run_id, args.log.name)
        if args.screenshot:
            copy_evidence(args.screenshot, scratch / "evidence" / run_id, args.screenshot.name)
        (scratch / "entries" / f"{slug}.json").write_text(json.dumps(entry, indent=2) + "\n")

        checked = subprocess.run([sys.executable, str(HERE / "check.py"), "--root", str(scratch), "--verbose"],
                                 capture_output=True, text=True)
        print(checked.stdout, end="")
        if checked.returncode != 0:
            print(checked.stderr, end="", file=sys.stderr)
            say("the checker refused this entry, so nothing was written; the reasons are above")
            return 1

        copy_evidence(args.log, evidence_dir, args.log.name)
        if args.screenshot:
            copy_evidence(args.screenshot, evidence_dir, args.screenshot.name)
        entry_path.parent.mkdir(parents=True, exist_ok=True)
        entry_path.write_text(json.dumps(entry, indent=2) + "\n")

    print(f"record: wrote {entry_path.relative_to(Path(args.root))} with {len(entry['runs'])} run(s), "
          f"rating {entry['rating']}")
    print("record: commit entries/ and evidence/ together; the checker runs in CI on every push")
    return 0


if __name__ == "__main__":
    sys.exit(main())
