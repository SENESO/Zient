#!/usr/bin/env python3
"""Compile gettext .po files to .mo with nothing but the standard library.

The image needs .mo files, and the machine that builds it should not need
gettext installed to produce them. Same output as msgfmt for the cases we use.

Usage: tools/po2mo.py locale/ar/LC_MESSAGES/*.po -o mkosi.extra/usr/share/locale
"""

import argparse
import pathlib
import struct
import sys


def parse_po(text):
    entries = {}
    msgid = None
    msgstr = None
    section = None

    def flush():
        nonlocal msgid, msgstr, section
        if msgid is not None and msgstr is not None:
            entries[msgid] = msgstr
        msgid = None
        msgstr = None

    for raw in text.splitlines():
        line = raw.rstrip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("msgid "):
            flush()
            section = "id"
            msgid = _unquote(line[len("msgid ") :])
        elif line.startswith("msgstr "):
            section = "str"
            msgstr = _unquote(line[len("msgstr ") :])
        elif line.startswith('"'):
            if section == "id":
                msgid = (msgid or "") + _unquote(line)
            elif section == "str":
                msgstr = (msgstr or "") + _unquote(line)
    flush()
    return entries


def _unquote(value):
    value = value.strip()
    if not (value.startswith('"') and value.endswith('"')):
        return value
    body = value[1:-1]
    out = []
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body):
            nxt = body[i + 1]
            out.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(nxt, nxt))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def compile_mo(entries, path):
    pairs = sorted(entries.items())
    n = len(pairs)
    orig_table_off = 7 * 4
    trans_table_off = orig_table_off + n * 8
    data_off = trans_table_off + n * 8

    orig_blob = b""
    trans_blob = b""
    orig_entries = []
    trans_entries = []

    offset = data_off
    for key, _value in pairs:
        key_bytes = key.encode("utf-8")
        orig_entries.append((len(key_bytes), offset))
        orig_blob += key_bytes + b"\0"
        offset += len(key_bytes) + 1
    for _key, value in pairs:
        value_bytes = value.encode("utf-8")
        trans_entries.append((len(value_bytes), offset))
        trans_blob += value_bytes + b"\0"
        offset += len(value_bytes) + 1

    header = struct.pack("<7I", 0x950412DE, 0, n, orig_table_off, trans_table_off, 0, 0)
    tables = b"".join(struct.pack("<2I", *entry) for entry in orig_entries)
    tables += b"".join(struct.pack("<2I", *entry) for entry in trans_entries)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + tables + orig_blob + trans_blob)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("po", nargs="+", type=pathlib.Path)
    parser.add_argument("-o", "--output", required=True, type=pathlib.Path, help="locale root, e.g. mkosi.extra/usr/share/locale")
    args = parser.parse_args(argv)

    for po in args.po:
        entries = parse_po(po.read_text(encoding="utf-8"))
        if "" not in entries:
            print(f"{po}: no header entry (msgid \"\")", file=sys.stderr)
            return 1
        lang = po.parent.parent.name
        target = args.output / lang / "LC_MESSAGES" / (po.stem + ".mo")
        compile_mo(entries, target)
        print(f"{po} -> {target} ({len(entries) - 1} messages)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
