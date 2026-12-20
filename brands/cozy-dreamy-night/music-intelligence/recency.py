"""Report recent index observations without overwriting historical benchmarks.

Relative ages are estimates, not actual publication dates. Days and weeks use
displayed units; month/year labels are deliberately excluded from 30-day totals.
The original snapshot was collected on 2026-12-10.
"""
import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
WINDOWS = (30, 90)


def age_observation(row, fallback_date):
    observed = date.fromisoformat(row.get("collection_date") or fallback_date)
    value = row.get("publication_date")
    if value:
        age = (observed - date.fromisoformat(value)).days
        return ("exact", age) if age >= 0 else ("unknown", None)
    match = re.search(r"\b(\d+)\s+(day|week|month|year)s?\s+ago\b",
                      row.get("metadata_raw", ""), re.IGNORECASE)
    if not match:
        return "unknown", None
    count, unit = int(match[1]), match[2].lower()
    if unit not in ("day", "week"):
        return "relative_coarse", None
    return "relative_estimate", count * (7 if unit == "week" else 1)


def build_report(rows, fallback_date):
    # Deduplicate independently by ID within each segment. Prefer exact dates,
    # then the earliest observed estimate; conflicting estimates are not averaged.
    segments = defaultdict(dict)
    priority = {"exact": 0, "relative_estimate": 1, "relative_coarse": 2, "unknown": 3}
    for row in rows:
        if int(row.get("duration_seconds") or 0) < 1200 or not row.get("video_id"):
            continue
        basis, age = age_observation(row, fallback_date)
        observation = (basis, age)
        keys = ["All", "category:" + row["query_category"]]
        if row.get("market_hint"):
            keys.append("market:" + row["market_hint"])
        for key in keys:
            existing = segments[key].get(row["video_id"])
            if existing is None or priority[basis] < priority[existing[0]]:
                segments[key][row["video_id"]] = observation
    result = []
    for key in sorted(segments, key=lambda x: (x != "All", x)):
        items = list(segments[key].values())
        entry = {"segment": key, "eligible_unique_videos": len(items)}
        for window in WINDOWS:
            for basis in ("exact", "relative_estimate"):
                entry[f"{basis}_{window}d"] = sum(
                    b == basis and age is not None and 0 <= age < window for b, age in items)
        entry["coarse_relative_excluded"] = sum(b == "relative_coarse" for b, _ in items)
        entry["unknown_date"] = sum(b == "unknown" for b, _ in items)
        result.append(entry)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=HERE / "discovery-hits.csv")
    parser.add_argument("--snapshot-date", required=True, help="Collection date for legacy rows without collection_date")
    parser.add_argument("--output", type=Path, help="Write a new CSV; omit for JSON on stdout")
    args = parser.parse_args()
    date.fromisoformat(args.snapshot_date)
    with args.input.open(encoding="utf-8", newline="") as stream:
        report = build_report(csv.DictReader(stream), args.snapshot_date)
    if args.output:
        if args.output.resolve() == args.input.resolve():
            parser.error("Output must not overwrite input")
        with args.output.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(report[0]))
            writer.writeheader()
            writer.writerows(report)
    else:
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
