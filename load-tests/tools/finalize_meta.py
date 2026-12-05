#!/usr/bin/env python3
"""Add the actual workload window to a run's meta file.

The window is taken from the first and last http_reqs sample in the k6 CSV,
so it reflects when load was really applied, not when the k6 process exited.

Usage: finalize_meta.py <path-prefix>
       (reads <prefix>-meta.json and <prefix>-metrics.csv, rewrites the meta file)
"""
import csv
import json
import sys
from datetime import datetime, timezone


def iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(prefix):
    meta_path = prefix + "-meta.json"
    meta = json.load(open(meta_path))

    first = last = None
    count = 0
    with open(prefix + "-metrics.csv") as f:
        for row in csv.DictReader(f):
            if row["metric_name"] != "http_reqs":
                continue
            ts = int(row["timestamp"])
            first = ts if first is None or ts < first else first
            last = ts if last is None or ts > last else last
            count += 1

    if first is None:
        meta["workload_start_utc"] = None
        meta["workload_end_utc"] = None
        meta["workload_note"] = "no http_reqs samples in CSV"
    else:
        meta["workload_start_utc"] = iso(first)
        meta["workload_end_utc"] = iso(last)
        meta["workload_seconds"] = last - first
        meta["http_requests_in_csv"] = count

    # Keep the process times under explicit names
    if "start_utc" in meta:
        meta["k6_process_start_utc"] = meta.pop("start_utc")
    if "end_utc" in meta:
        meta["k6_process_exit_utc"] = meta.pop("end_utc")

    json.dump(meta, open(meta_path, "w"), indent=1)
    print(f"{meta.get('test_id')}: workload {meta['workload_start_utc']} -> {meta['workload_end_utc']}")


if __name__ == "__main__":
    main(sys.argv[1])
