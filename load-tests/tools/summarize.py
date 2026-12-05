#!/usr/bin/env python3
"""Build a comparison table from finished runs.

Usage: summarize.py <results-dir> <out-csv>
       Reads every *-meta.json in <results-dir> plus the matching
       -summary.json, -cloudwatch.json and -loadgen.csv files.

CloudWatch statistics use full minutes only. Missing datapoints are excluded
from averages and reported as present/expected, never counted as 0 or 100.
Load generator statistics use only samples inside the workload window.
"""
import csv
import glob
import json
import os
import statistics
import sys
from datetime import datetime, timezone


def k6(summary, metric, field, default=None):
    m = summary["metrics"].get(metric)
    return default if m is None else m.get(field, default)


def epoch(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def cw_series(cw, field):
    full = [m for m in cw["minutes"] if m["full_minute"]] if cw else []
    vals = [m[field] for m in full if m[field] is not None]
    return vals, len(full)


def fmt(v, d=1):
    return "n/a" if v is None else f"{v:.{d}f}"


def row_for(meta_path):
    base = meta_path[: -len("-meta.json")]
    meta = json.load(open(meta_path))
    summary = json.load(open(base + "-summary.json"))
    cw = json.load(open(base + "-cloudwatch.json")) if os.path.exists(base + "-cloudwatch.json") else None

    lo, hi = epoch(meta["workload_start_utc"]), epoch(meta["workload_end_utc"])
    idle, k6cpu, k6rss, free_mb, swap_mb = [], [], [], [], []
    if os.path.exists(base + "-loadgen.csv"):
        with open(base + "-loadgen.csv") as f:
            for r in csv.DictReader(f):
                try:
                    if not lo <= float(r["epoch"]) <= hi:
                        continue
                    idle.append(float(r["cpu_idle_pct"]))
                    k6cpu.append(float(r["k6_cpu_pct"]))
                    k6rss.append(float(r["k6_rss_mb"]))
                    if r.get("mem_free_mb"):
                        free_mb.append(float(r["mem_free_mb"]))
                    if r.get("swap_used_mb"):
                        swap_mb.append(float(r["swap_used_mb"]))
                except (ValueError, KeyError):
                    pass

    out = {
        "test_id": meta["test_id"],
        "condition": meta.get("condition", ""),
        "trial": meta.get("trial", ""),
        "vus": meta["vus"],
        "think_time_s": meta.get("think_time"),
        "workload_start_utc": meta["workload_start_utc"],
        "workload_end_utc": meta["workload_end_utc"],
        "iterations": k6(summary, "iterations", "count", 0),
        "tx_success_pct": 100 * k6(summary, "transaction_success", "value", 0),
        "tx_failed": k6(summary, "transactions_failed", "count", 0),
        "tx_avg_ms": k6(summary, "transaction_duration", "avg"),
        "tx_p95_ms": k6(summary, "transaction_duration", "p(95)"),
        "tx_max_ms": k6(summary, "transaction_duration", "max"),
        "http_avg_ms": k6(summary, "http_req_duration", "avg"),
        "http_p95_ms": k6(summary, "http_req_duration", "p(95)"),
        "http_failed_pct": 100 * k6(summary, "http_req_failed", "value", 0),
        "http_5xx_pct": 100 * k6(summary, "http_5xx_rate", "value", 0),
        "req_per_s": k6(summary, "http_reqs", "rate"),
        "tx_per_s": k6(summary, "transactions_completed", "rate"),
    }

    for field, key in [("cpu_utilization_pct", "cw_cpu"), ("mem_used_pct", "cw_mem"),
                       ("http_5xx_rate_pct", "cw_5xx_rate"), ("synthetic_duration_ms", "cw_syn_dur"),
                       ("synthetic_success_pct", "cw_syn_ok")]:
        vals, expected = cw_series(cw, field)
        out[f"{key}_avg"] = statistics.mean(vals) if vals else None
        out[f"{key}_max"] = max(vals) if vals else None
        out[f"{key}_min"] = min(vals) if vals else None
        out[f"{key}_present"] = f"{len(vals)}/{expected}"

    overlap = [p for p in cw["credit_periods"] if p["overlaps_workload"]] if cw else []
    bal = [p["credit_balance_min"] for p in overlap if p["credit_balance_min"] is not None]
    sur = [p["surplus_balance_max"] for p in overlap if p["surplus_balance_max"] is not None]
    out["credit_balance_min"] = min(bal) if bal else None
    out["credit_surplus_max"] = max(sur) if sur else None
    out["cw_settled"] = cw.get("settled") if cw else None

    out["loadgen_idle_min"] = min(idle) if idle else None
    out["loadgen_idle_avg"] = statistics.mean(idle) if idle else None
    out["k6_cpu_max"] = max(k6cpu) if k6cpu else None
    out["k6_rss_max_mb"] = max(k6rss) if k6rss else None
    out["loadgen_free_min_mb"] = min(free_mb) if free_mb else None
    out["loadgen_swap_max_mb"] = max(swap_mb) if swap_mb else None
    out["loadgen_samples"] = len(idle)
    return out


def main(results_dir, out_csv):
    rows = [row_for(p) for p in glob.glob(os.path.join(results_dir, "*-meta.json"))]
    rows.sort(key=lambda r: (str(r["condition"]), r["vus"], str(r["trial"]), r["test_id"]))
    if not rows:
        print("no runs found")
        return
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print("| Test ID | VUs | Iter | Tx OK % | Tx avg / p95 ms | HTTP avg / p95 ms | 5xx % (k6) | req/s | tx/s "
          "| CPU avg / max % | Mem max % | 5xx rate max % (CW) | Canary dur avg / max ms | Canary OK min % "
          "| CW points | Credit min | Surplus max | Loadgen idle min % | k6 CPU max % |")
    print("|" + "---|" * 19)
    for r in rows:
        print(f"| {r['test_id']} | {r['vus']} | {r['iterations']} | {fmt(r['tx_success_pct'], 2)} "
              f"| {fmt(r['tx_avg_ms'])} / {fmt(r['tx_p95_ms'])} | {fmt(r['http_avg_ms'])} / {fmt(r['http_p95_ms'])} "
              f"| {fmt(r['http_5xx_pct'], 2)} | {fmt(r['req_per_s'])} | {fmt(r['tx_per_s'])} "
              f"| {fmt(r['cw_cpu_avg'])} / {fmt(r['cw_cpu_max'])} | {fmt(r['cw_mem_max'])} | {fmt(r['cw_5xx_rate_max'], 2)} "
              f"| {fmt(r['cw_syn_dur_avg'], 0)} / {fmt(r['cw_syn_dur_max'], 0)} | {fmt(r['cw_syn_ok_min'], 0)} "
              f"| {r['cw_cpu_present']} | {fmt(r['credit_balance_min'])} | {fmt(r['credit_surplus_max'])} "
              f"| {fmt(r['loadgen_idle_min'])} | {fmt(r['k6_cpu_max'])} |")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
