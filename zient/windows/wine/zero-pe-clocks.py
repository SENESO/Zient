#!/usr/bin/env python3
"""Zero the clocks inside Windows modules, in place, and say what it did.

Run over the staged tree after strip and before the tree is pinned to the epoch.

Why a pass and not a flag: the modules that differ between two builds of one
source are not all made by one tool. The linker writes the ones the C compiler
produced and it takes --no-insert-timestamp; widl writes the metadata files and
has no such option; whatever comes next will be a third case. A pass over the
finished tree covers every producer, needs no cooperation from any of them, and
its correctness is checkable in one line - after it, two builds of one source
must produce equal manifests.

Three fields carry a clock in a module, and none of them is the file's own mtime:

  the COFF header's TimeDateStamp;
  the export directory's TimeDateStamp, when the module has exports;
  every debug directory entry's TimeDateStamp, when it has debug directories.

Each is found from the structure that holds it rather than from a fixed byte
position, and each is written as four zero bytes, so no size changes and nothing
else in the file moves.

The module is identified by its own signature, not by its extension: MZ at 0,
the COFF header offset at 0x3c, "PE\\0\\0" there. That covers dll, exe, sys, drv,
cpl, ocx, acm, dll16 and the .winmd files, and it leaves a .tlb alone, which is
not a PE and carries a fixed constant instead of a clock.
"""

import os
import struct
import sys


def u16(b, o):
    return struct.unpack_from('<H', b, o)[0]


def u32(b, o):
    return struct.unpack_from('<I', b, o)[0]


def put32(b, o, v):
    struct.pack_into('<I', b, o, v)


def rva_to_offset(rva, sections):
    for va, vsize, rawsize, rawptr in sections:
        span = max(vsize, rawsize)
        if va <= rva < va + span:
            return rva - va + rawptr
    return None


def zero_module(path):
    """Return a dict of what was found and zeroed, or None when it is not a PE."""
    with open(path, 'rb') as f:
        data = bytearray(f.read())
    if len(data) < 0x40 or data[0:2] != b'MZ':
        return None
    lfanew = u32(data, 0x3c)
    if lfanew + 24 > len(data) or data[lfanew:lfanew + 4] != b'PE\0\0':
        return None
    coff = lfanew + 4
    nsec = u16(data, coff + 2)
    opt_size = u16(data, coff + 16)
    opt = coff + 20
    if opt + 2 > len(data):
        return None
    magic = u16(data, opt)
    if magic == 0x10b:
        nrva_off, dd_off = opt + 92, opt + 96
    elif magic == 0x20b:
        nrva_off, dd_off = opt + 108, opt + 112
    else:
        return None

    sections = []
    sec = opt + opt_size
    for i in range(nsec):
        o = sec + i * 40
        if o + 40 > len(data):
            break
        sections.append((u32(data, o + 12), u32(data, o + 8), u32(data, o + 16), u32(data, o + 20)))

    result = {'header': 0, 'export': 0, 'checksum': 0, 'debug': 0, 'debug_entries': 0}
    before = bytes(data)

    # the COFF header's own timestamp
    if u32(data, coff + 4) != 0:
        result['header'] = 1
    put32(data, coff + 4, 0)

    # The optional header's CheckSum. It is the one header field that can carry a
    # clock indirectly: it is computed over the image, so if it was computed before
    # the timestamp above was zeroed it holds that build's own time inside a field
    # nothing in our pipeline ever touches - and two builds then differ in the
    # headers while every section is identical, which is exactly what runs 49 and
    # 50 showed. Nothing in our stack verifies it: Wine does not, and Windows only
    # does for certain boot-start drivers, none of which we ship.
    if opt + 68 <= len(data):
        if u32(data, opt + 64) != 0:
            result['checksum'] = 1
        put32(data, opt + 64, 0)

    nrva = u32(data, nrva_off) if nrva_off + 4 <= len(data) else 0
    if nrva > 0 and dd_off + 8 <= len(data):
        exp_rva, exp_size = u32(data, dd_off), u32(data, dd_off + 4)
        if exp_rva and exp_size:
            off = rva_to_offset(exp_rva, sections)
            if off is not None and off + 8 <= len(data):
                if u32(data, off + 4) != 0:
                    result['export'] = 1
                put32(data, off + 4, 0)
    if nrva > 6 and dd_off + 7 * 8 <= len(data):
        dbg_rva, dbg_size = u32(data, dd_off + 6 * 8), u32(data, dd_off + 6 * 8 + 4)
        if dbg_rva and dbg_size:
            off = rva_to_offset(dbg_rva, sections)
            if off is not None:
                for i in range(dbg_size // 28):
                    e = off + i * 28
                    if e + 28 > len(data):
                        break
                    if u32(data, e + 4) != 0:
                        result['debug'] = 1
                    put32(data, e + 4, 0)
                    result['debug_entries'] += 1

    if bytes(data) != before:
        with open(path, 'r+b') as f:
            f.seek(0)
            f.write(data)
    return result


def main(argv):
    if len(argv) != 2:
        sys.stderr.write('zero-pe-clocks.py: one argument, the directory to walk\n')
        return 2
    root = argv[1]
    if not os.path.isdir(root):
        sys.stderr.write('zero-pe-clocks.py: %s is not a directory\n' % root)
        return 2
    scanned = modules = 0
    headers = exports = checksums = debugs = debug_entries = 0
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            if os.path.islink(path):
                continue
            scanned += 1
            try:
                r = zero_module(path)
            except Exception as exc:  # a module we cannot parse is reported, never fatal
                sys.stderr.write('zero-pe-clocks.py: %s: %s\n' % (path, exc))
                continue
            if r is None:
                continue
            modules += 1
            headers += r['header']
            exports += r['export']
            checksums += r['checksum']
            debugs += r['debug']
            debug_entries += r['debug_entries']
    print('   files scanned %d, Windows modules %d, files skipped %d' % (scanned, modules, scanned - modules))
    print('   header timestamp zeroed in %d, export timestamp in %d, checksum in %d, %d debug entries in %d modules'
          % (headers, exports, checksums, debug_entries, debugs))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
