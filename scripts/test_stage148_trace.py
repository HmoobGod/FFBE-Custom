"""Synthetic reports and an authored host ELF exercise the Stage148 private reader."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import stage148_trace as trace

HEADER = "101 reason=5 (native crash) status=11"
SECTION = "Crashing thread frames (up to 16):"
FRAME = "#0 libgame.so rel_pc=0x20 symbol withheld +0x0"


class TraceTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.report = self.work / "PRIVATE_REPORT"

    def history(self, *lines):
        self.report.write_text("\n".join([trace.REPORT_HEADER, *lines]))
        return trace.read_exits(self.report)

    def test_multiple_exits_and_private_fields(self):
        exits = self.history(HEADER, SECTION, FRAME,
                             "#1 other module rel_pc=0x40 symbol withheld +0x0",
                             "102 reason=2 (signaled) status=9",
                             "", "Persistent startup events", "PRIVATE_PLAYER")
        event = trace.select_exit(exits, 101)
        self.assertEqual(event["frames"], [(0, True, 32), (1, False, 64)])
        with self.assertRaises(ValueError):
            trace.select_exit(exits, 102)
        self.assertNotIn("PRIVATE", repr(exits))

    def test_duplicate_or_missing_timestamp(self):
        exits = self.history(HEADER, HEADER)
        for timestamp in [101, 103]:
            with self.assertRaises(ValueError):
                trace.select_exit(exits, timestamp)

    def test_missing_trace(self):
        exits = self.history(HEADER, "Native trace unavailable (not retained).")
        self.assertEqual(trace.select_exit(exits, 101)["frames"], [])

    def test_damaged_boundaries(self):
        for lines in [(HEADER, FRAME), (HEADER, "102 reason=5 (truncated", SECTION, FRAME),
                      (HEADER, SECTION, FRAME, FRAME), (HEADER, SECTION, "#0 invalid"),
                      (HEADER, SECTION, "No frames retained.", FRAME)]:
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                self.history(*lines)

    def test_strict_symbol_ranges(self):
        table = ("  1: 00000010 16 FUNC GLOBAL DEFAULT 4 s1\n"
                 "  2: 00000018 8 FUNC WEAK DEFAULT 4 s2\n"
                 "  3: 00000020 0 FUNC WEAK DEFAULT 4 zero\n"
                 "  4: 00000010 16 OBJECT GLOBAL DEFAULT 4 not_a_function\n")
        mapped = trace.symbolicate([(0, True, 24), (1, True, 32), (2, False, 16)],
                                   trace.functions(table))
        self.assertEqual([m["name"] for m in mapped[0]["covering_exports"]], ["s1", "s2"])
        self.assertEqual(mapped[1]["covering_exports"], [])
        self.assertEqual(len(mapped), 2)

    def test_private_path_errors(self):
        result = subprocess.run([sys.executable, trace.__file__, self.report], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(b"PRIVATE", result.stdout + result.stderr)

    def test_elf_pipeline_and_pin_refusal(self):
        # Compile an original fixture for the host. Only the test substitutes its digest.
        elf = self.work / "synthetic.so"
        subprocess.run(["cc", "-x", "c", "-shared", "-fPIC", "-o", elf, "-"],
                       input=b"int fixture(int x) { return x+1; }", check=True)
        apk = self.work / "synthetic.zip"
        with zipfile.ZipFile(apk, "w") as archive:
            archive.write(elf, trace.LIB)
        with self.assertRaises(ValueError):
            trace.load_symbols(apk)
        with apk.open("rb") as f, patch.object(trace, "APK_SHA256", trace.file_digest(f)):
            elf_hash, symbols = trace.load_symbols(apk)
        with elf.open("rb") as f:
            self.assertEqual(elf_hash, trace.file_digest(f))
        start, _, _ = next(s for s in symbols if s[2] == "fixture")
        self.assertEqual(trace.symbolicate([(0, True, start)], symbols)[0]["covering_exports"],
                         [{"name": "fixture", "offset": "0x0"}])


if __name__ == "__main__":
    unittest.main()
