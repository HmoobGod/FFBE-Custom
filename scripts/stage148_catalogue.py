"""Count cost shapes in the decoded JSON groups of a private GachaEntry reply."""

import argparse
import json
from pathlib import Path
import re
import sys

DETAIL_TAG = "IC0ueV5s"
COST_FIELD = "0GgK6ytT"
BANNER_ID = "X1IuZnj2"
DETAIL_ID = "nqzG3b2v"
ENTRY = re.compile(r"[0-9]+:[0-9]+:[0-9]+:[0-9]+")
MAX_BYTES = 16 * 1024 * 1024


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj


def summarize(groups):
    if not isinstance(groups, dict) or DETAIL_TAG not in groups:
        raise ValueError("missing detail group")
    rows = groups[DETAIL_TAG]
    if not isinstance(rows, list):
        raise ValueError("invalid detail group")

    result = {
        "detail_rows": len(rows),
        "empty_cost_rows": 0,
        "single_cost_rows": 0,
        "multi_cost_rows": 0,
        "invalid_rows": 0,
    }
    for row in rows:
        if not isinstance(row, dict) or not all(
            isinstance(row.get(key), str) and row[key] for key in (BANNER_ID, DETAIL_ID)
        ):
            result["invalid_rows"] += 1
            continue
        cost = row.get(COST_FIELD)
        if not isinstance(cost, str):
            result["invalid_rows"] += 1
        elif cost == "":
            result["empty_cost_rows"] += 1
        else:
            entries = cost.split(",")
            if not all(ENTRY.fullmatch(entry) for entry in entries):
                result["invalid_rows"] += 1
            elif len(entries) > 1:
                result["multi_cost_rows"] += 1
            else:
                result["single_cost_rows"] += 1
    return result


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Inspect decoded JSON reply groups offline. Verify the originating "
            "GachaEntryRequest (rj6dxU9w) separately. GachaInfo uses the same detail group. "
            "Output contains counts only. A multi-cost row is a lead to correlate with a "
            "device trace. An empty string is valid for free or ticket-only offers."
        )
    )
    parser.add_argument("groups", type=Path, help="private decoded JSON groups file")
    args = parser.parse_args()
    try:
        with args.groups.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("input too large")
        groups = json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys)
        result = summarize(groups)
    except (OSError, ValueError, RecursionError):
        print("Unreadable, oversized, or invalid decoded detail payload.", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    if not result["detail_rows"] or result["invalid_rows"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
