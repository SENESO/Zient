#!/usr/bin/env python3
"""Read a pins file, and refuse to guess at its keys.

    pins.py FILE [--need KEY[,KEY...]] [--get KEY]

A pins file is a contract between whoever writes the version and the hash and
whoever consumes them: the workflow that downloads, the launcher that fetches at
run time, the smoke test that checks the result. A consumer that names a key the
file does not have fails at the worst moment - after the download step started,
in a CI run nobody is watching - so every consumer states its keys here and this
exits before anything is fetched.

--need prints the values it was asked for, one `key=value` per line, so a shell
can read them without a second jq path; --get prints one value and nothing else.
"""
import json
import sys


def main(argv):
    args = argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    path = args[0]
    need = []
    get = None
    rest = args[1:]
    while rest:
        flag = rest.pop(0)
        if flag == "--need":
            need += [k.strip() for k in rest.pop(0).split(",") if k.strip()]
        elif flag == "--get":
            get = rest.pop(0)
        else:
            print(f"pins.py: unknown argument {flag}", file=sys.stderr)
            return 2
    try:
        with open(path) as handle:
            pins = json.load(handle)
    except FileNotFoundError:
        print(f"pins.py: no pins file at {path}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"pins.py: {path} is not JSON: {exc}", file=sys.stderr)
        return 2
    if get is not None:
        need.append(get)
    missing = [k for k in need if k not in pins or pins[k] in ("", None)]
    if missing:
        print(f"pins.py: {path} does not carry {', '.join(missing)}", file=sys.stderr)
        print(f"pins.py: it carries {', '.join(sorted(pins))}", file=sys.stderr)
        return 2
    if get is not None:
        print(pins[get])
        return 0
    for key in need:
        print(f"{key}={pins[key]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
