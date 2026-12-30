#!/usr/bin/env python3
"""The clock pass zeroes three fields, writes nothing else, and skips what is not a PE.

The pass rewrites bytes inside every module the package ships, so a wrong offset
would not fail a build - it would corrupt a DLL quietly and the smoke test would
find it much later. These tests build modules with known timestamps at known
places, run the pass, and check that exactly those four-byte fields changed.
"""

import os
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'zero-pe-clocks.py')


def build_pe(magic=0x10b, nsec=1, header_ts=0x11223344, export_ts=0x55667788,
             checksum=0xcafebabe, debug_ts=(0x99aabbcc, 0xddeeff00), size=0x800):
    """A module with one section, an export directory and two debug entries."""
    data = bytearray(size)
    struct.pack_into('<H', data, 0, 0x5a4d)          # MZ
    lfanew = 0x80
    struct.pack_into('<I', data, 0x3c, lfanew)
    data[lfanew:lfanew + 4] = b'PE\0\0'
    coff = lfanew + 4
    struct.pack_into('<H', data, coff, 0x14c if magic == 0x10b else 0x8664)
    struct.pack_into('<H', data, coff + 2, nsec)
    struct.pack_into('<I', data, coff + 4, header_ts)
    opt_size = 224 if magic == 0x10b else 240
    struct.pack_into('<H', data, coff + 16, opt_size)
    opt = coff + 20
    struct.pack_into('<H', data, opt, magic)
    if magic == 0x10b:
        nrva_off, dd_off = opt + 92, opt + 96
    else:
        nrva_off, dd_off = opt + 108, opt + 112
    struct.pack_into('<I', data, nrva_off, 16)
    struct.pack_into('<I', data, opt + 64, checksum)
    # section: .text, RVA 0x1000, raw at 0x400, size 0x400
    sec = opt + opt_size
    data[sec:sec + 8] = b'.text\0\0\0'
    struct.pack_into('<I', data, sec + 8, 0x400)     # VirtualSize
    struct.pack_into('<I', data, sec + 12, 0x1000)   # VirtualAddress
    struct.pack_into('<I', data, sec + 16, 0x400)    # SizeOfRawData
    struct.pack_into('<I', data, sec + 20, 0x400)    # PointerToRawData
    # export directory at RVA 0x1100 -> file 0x500
    struct.pack_into('<I', data, dd_off, 0x1100)
    struct.pack_into('<I', data, dd_off + 4, 40)
    struct.pack_into('<I', data, 0x500 + 4, export_ts)
    # debug directory at RVA 0x1200 -> file 0x600, two 28-byte entries
    struct.pack_into('<I', data, dd_off + 6 * 8, 0x1200)
    struct.pack_into('<I', data, dd_off + 6 * 8 + 4, 56)
    for i, ts in enumerate(debug_ts):
        struct.pack_into('<I', data, 0x600 + i * 28 + 4, ts)
    return data


class ZeroPeClocks(unittest.TestCase):
    def run_tool(self, tree):
        return subprocess.run([sys.executable, TOOL, tree], capture_output=True, text=True)

    def test_zeroes_the_three_fields_and_nothing_else(self):
        for magic in (0x10b, 0x20b):
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, 'm.dll')
                original = build_pe(magic=magic)
                with open(path, 'wb') as f:
                    f.write(original)
                r = self.run_tool(d)
                self.assertEqual(r.returncode, 0, r.stderr)
                with open(path, 'rb') as f:
                    after = f.read()
                self.assertEqual(len(after), len(original), 'the size moved')
                lfanew = 0x80
                coff = lfanew + 4
                opt = coff + 20
                self.assertEqual(struct.unpack_from('<I', after, coff + 4)[0], 0)
                self.assertEqual(struct.unpack_from('<I', after, opt + 64)[0], 0, 'checksum')
                self.assertEqual(struct.unpack_from('<I', after, 0x500 + 4)[0], 0)
                self.assertEqual(struct.unpack_from('<I', after, 0x600 + 4)[0], 0)
                self.assertEqual(struct.unpack_from('<I', after, 0x600 + 28 + 4)[0], 0)
                # everything outside those four-byte fields is untouched
                changed = [i for i in range(len(original)) if original[i] != after[i]]
                allowed = set()
                for off in (coff + 4, opt + 64, 0x500 + 4, 0x600 + 4, 0x600 + 28 + 4):
                    allowed.update(range(off, off + 4))
                self.assertTrue(set(changed) <= allowed, 'bytes outside the fields changed: %s' % (sorted(set(changed) - allowed)[:8]))
                self.assertIn('Windows modules 1', r.stdout)

    def test_leaves_a_tlb_and_a_stray_mz_alone(self):
        with tempfile.TemporaryDirectory() as d:
            tlb = os.path.join(d, 'activeds.tlb')
            with open(tlb, 'wb') as f:
                f.write(bytes(range(256)) * 4)
            mz = os.path.join(d, 'notpe.bin')
            data = bytearray(0x200)
            struct.pack_into('<H', data, 0, 0x5a4d)
            struct.pack_into('<I', data, 0x3c, 0x180)   # points at zeros, not "PE\0\0"
            with open(mz, 'wb') as f:
                f.write(bytes(data))
            r = self.run_tool(d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('Windows modules 0', r.stdout)
            with open(tlb, 'rb') as f:
                self.assertEqual(f.read(), bytes(range(256)) * 4)

    def test_a_module_with_no_exports_or_debug_is_still_handled(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'plain.dll')
            data = build_pe()
            # empty both data directories
            opt = 0x80 + 4 + 20
            struct.pack_into('<I', data, opt + 96, 0)
            struct.pack_into('<I', data, opt + 96 + 4, 0)
            struct.pack_into('<I', data, opt + 96 + 6 * 8, 0)
            struct.pack_into('<I', data, opt + 96 + 6 * 8 + 4, 0)
            with open(path, 'wb') as f:
                f.write(data)
            r = self.run_tool(d)
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(path, 'rb') as f:
                after = f.read()
            self.assertEqual(struct.unpack_from('<I', after, 0x80 + 8)[0], 0)
            self.assertEqual(len(after), len(data))

    def test_it_says_what_it_did(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'a.dll'), 'wb') as f:
                f.write(build_pe())
            r = self.run_tool(d)
            self.assertIn('files scanned 1', r.stdout)
            self.assertIn('header timestamp zeroed in 1', r.stdout)
            self.assertIn('checksum in 1', r.stdout)
            self.assertIn('export timestamp in 1', r.stdout)
            self.assertIn('2 debug entries in 1 modules', r.stdout)


if __name__ == '__main__':
    unittest.main()
