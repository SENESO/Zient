#!/usr/bin/env python3
"""Print what a module's headers say, region by region, so two builds can be compared.

The section hashes answer "did a section move". This answers the other half: the
headers, which no section hash covers - the DOS header, the COFF file header, the
optional header and the section table, each hashed separately, plus the three
numeric fields that are the only things in a header that can plausibly differ
between two builds of one source:

  CheckSum, in the optional header - nothing in our pipeline recomputes it, so it
  can differ between builds while every section is identical;
  PointerToSymbolTable and NumberOfSymbols, in the COFF header - a symbol table
  left behind by one tool and not another shows up here and nowhere else.

A .winmd is the sharpest case: one section, and a header that is a static
initialiser with every field but the checksum at a constant.
"""

import hashlib
import struct
import sys


def u16(b, o):
    return struct.unpack_from('<H', b, o)[0]


def u32(b, o):
    return struct.unpack_from('<I', b, o)[0]


def digest(b):
    return hashlib.sha256(b).hexdigest()


def main(argv):
    if len(argv) != 2:
        sys.stderr.write('pe-headers.py: one argument, a PE file\n')
        return 2
    with open(argv[1], 'rb') as f:
        data = f.read()
    if len(data) < 0x40 or data[0:2] != b'MZ':
        print('not a PE file')
        return 0
    lfanew = u32(data, 0x3c)
    if lfanew + 24 > len(data) or data[lfanew:lfanew + 4] != b'PE\0\0':
        print('MZ header but no PE signature')
        return 0
    coff = lfanew + 4
    nsec = u16(data, coff + 2)
    opt_size = u16(data, coff + 16)
    opt = coff + 20
    sec = opt + opt_size
    magic = u16(data, opt) if opt + 2 <= len(data) else 0

    print('dos header        %s (%d bytes)' % (digest(data[0:0x40]), 0x40))
    print('coff header       %s (%d bytes)' % (digest(data[coff:coff + 20]), 20))
    print('optional header   %s (%d bytes, magic 0x%x)' % (digest(data[opt:opt + opt_size]), opt_size, magic))
    table = data[sec:sec + 40 * nsec]
    print('section table     %s (%d bytes, %d sections)' % (digest(table), len(table), nsec))

    checksum = u32(data, opt + 64) if opt + 68 <= len(data) else -1
    print('checksum          %d (0x%x)' % (checksum, checksum & 0xffffffff))
    print('symbol table      pointer %d, symbols %d' % (u32(data, coff + 8), u32(data, coff + 12)))
    print('characteristics   0x%x' % u16(data, coff + 18))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
