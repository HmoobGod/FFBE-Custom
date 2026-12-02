"""Synthetic host checks for the Stage148 decoded catalogue diagnostic."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from stage148_catalogue import BANNER_ID, COST_FIELD, DETAIL_ID, DETAIL_TAG, MAX_BYTES, summarize


def detail_row(cost):
    return {COST_FIELD: cost, BANNER_ID: "100", DETAIL_ID: "1001"}


class CatalogueTest(unittest.TestCase):
    def test_mixed_shapes(self):
        rows = [detail_row(cost) for cost in
                ("", "50:0:250:1", "50:0:250:1,51:0:100:1")]
        self.assertEqual(summarize({DETAIL_TAG: rows}), {
            "detail_rows": 3, "empty_cost_rows": 1, "single_cost_rows": 1,
            "multi_cost_rows": 1, "invalid_rows": 0,
        })

    def test_invalid_rows(self):
        rows = [None, {}, {COST_FIELD: ""}, detail_row(None), detail_row(50),
                detail_row("50:0:250"), detail_row("50:0:250:1,")]
        self.assertEqual(summarize({DETAIL_TAG: rows})["invalid_rows"], len(rows))

    def check_cli(self, data, expected):
        with TemporaryDirectory() as directory:
            path = Path(directory, "PRIVATE_NAME.json")
            path.write_bytes(data)
            script = Path(__file__).with_name("stage148_catalogue.py")
            proc = subprocess.run([sys.executable, str(script), str(path)],
                                  capture_output=True, check=False)
        self.assertEqual(proc.returncode, expected)
        self.assertNotIn(b"PRIVATE", proc.stdout + proc.stderr)
        return proc

    def test_private_fields_and_no_wallet_or_ids_in_output(self):
        body = {DETAIL_TAG: [{**detail_row(""), BANNER_ID: "PRIVATE_BANNER"}],
                "unrelated": {"account": "PRIVATE_ACCOUNT"}}
        proc = self.check_cli(json.dumps(body).encode(), 0)
        self.assertEqual(json.loads(proc.stdout)["empty_cost_rows"], 1)

    def test_missing_and_wrong_groups(self):
        for data in (b'{}', b'[]', b'{"IC0ueV5s":{}}', b'{"t7n6cVWf":{"qrVcDe48":"PRIVATE"}}',
                     b'{"IC0ueV5s":null,"IC0ueV5s":[]}', b'PRIVATE'):
            with self.subTest(data=data):
                self.assertFalse(self.check_cli(data, 2).stdout)

    def test_empty_group_and_invalid_row_report_counts(self):
        for rows in ([], [{}]):
            proc = self.check_cli(json.dumps({DETAIL_TAG: rows}).encode(), 2)
            self.assertEqual(json.loads(proc.stdout)["detail_rows"], len(rows))

    def test_oversize(self):
        self.assertFalse(self.check_cli(b" " * (MAX_BYTES + 1), 2).stdout)


if __name__ == "__main__":
    unittest.main()
