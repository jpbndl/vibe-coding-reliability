#!/usr/bin/env python3
"""Analyze the formal trials.

Usage: analyze_formal.py <results-dir>
Needs formal-summary.csv from summarize.py in the same folder.

Writes to <results-dir>:
  formal-aggregate.csv        mean and sample SD per workload condition
  formal-minutes.csv          per-minute k6 + CloudWatch observations, all trials
  formal-analysis.md          tables, correlations, representative trials

Per-minute k6 values come from the transaction_duration samples in each
trial's metrics CSV, grouped by the UTC minute of the sample. Only full
minutes (entirely inside the workload window) are used for statistics.
"""
import csv
import glob
import json
import math
import os
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

ORDER = ["normal", "increased", "excessive"]
PHT = timezone(timedelta(hours=8))
FMT = "%Y-%m-%dT%H:%M:%SZ"


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def mean_sd(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None, None, 0
    sd = statistics.stdev(vals) if len(vals) > 1 else None
    return statistics.mean(vals), sd, len(vals)


def pearson(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    if len(pairs) < 3:
        return None, len(pairs)
    mx = statistics.mean(p[0] for p in pairs)
    my = statistics.mean(p[1] for p in pairs)
    sxy = sum((x - mx) * (y - my) for x, y in pairs)
    sxx = sum((x - mx) ** 2 for x, _ in pairs)
    syy = sum((y - my) ** 2 for _, y in pairs)
    if sxx == 0 or syy == 0:
        return None, len(pairs)
    return sxy / math.sqrt(sxx * syy), len(pairs)


def f(v, d=1):
    return "n/a" if v is None else f"{v:.{d}f}"


def ms(m, sd, d=1):
    return f"{f(m, d)} ± {f(sd, d)}"


def k6_minutes(prefix):
    """Mean and p95 of transaction_duration per UTC minute, plus transaction count."""
    by_min = defaultdict(list)
    with open(prefix + "-metrics.csv") as fh:
        for r in csv.DictReader(fh):
            if r["metric_name"] == "transaction_duration":
                t = datetime.fromtimestamp(int(r["timestamp"]), timezone.utc).replace(second=0)
                by_min[t.strftime(FMT)].append(float(r["metric_value"]))
    out = {}
    for k, v in by_min.items():
        v.sort()
        out[k] = {"tx_avg": statistics.mean(v), "tx_p95": v[min(len(v) - 1, int(0.95 * len(v)))], "tx_n": len(v)}
    return out


def main(results_dir):
    rows = list(csv.DictReader(open(os.path.join(results_dir, "formal-summary.csv"))))
    for r in rows:
        for k, v in r.items():
            if k not in ("test_id", "condition", "workload_start_utc", "workload_end_utc", "cw_settled") and not k.endswith("_present"):
                r[k] = num(v) if v != "" else None

    metrics = [
        ("iterations", "Iterations", 0),
        ("tx_success_pct", "Transaction success (%)", 2),
        ("tx_avg_ms", "Transaction duration avg (ms)", 1),
        ("tx_p95_ms", "Transaction duration p95 (ms)", 1),
        ("http_avg_ms", "HTTP response time avg (ms)", 1),
        ("http_p95_ms", "HTTP response time p95 (ms)", 1),
        ("http_5xx_pct", "HTTP 5xx rate, k6 (%)", 2),
        ("req_per_s", "Throughput (req/s)", 1),
        ("tx_per_s", "Throughput (tx/s)", 1),
        ("cw_cpu_avg", "CPU utilization avg (%)", 1),
        ("cw_cpu_max", "CPU utilization max (%)", 1),
        ("cw_mem_avg", "Memory utilization avg (%)", 1),
        ("cw_mem_max", "Memory utilization max (%)", 1),
        ("cw_5xx_rate_max", "HTTP 5xx error rate max, CloudWatch (%)", 2),
        ("cw_syn_dur_avg", "Synthetic transaction duration avg (ms)", 0),
        ("cw_syn_dur_max", "Synthetic transaction duration max (ms)", 0),
        ("cw_syn_ok_avg", "Synthetic success rate avg (%)", 1),
        ("cw_syn_ok_min", "Synthetic success rate min (%)", 1),
        ("credit_balance_min", "CPU credit balance min", 1),
        ("credit_surplus_max", "CPU surplus credit balance max", 1),
        ("loadgen_idle_min", "Load generator CPU idle min (%)", 1),
        ("k6_cpu_max", "k6 process CPU max (%)", 1),
    ]

    # Aggregate per condition
    agg = {}
    for c in ORDER:
        sel = [r for r in rows if r["condition"] == c]
        agg[c] = {key: mean_sd([r[key] for r in sel]) for key, _, _ in metrics}
    with open(os.path.join(results_dir, "formal-aggregate.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["metric"] + [f"{c}_{s}" for c in ORDER for s in ("mean", "sd", "n")])
        for key, label, _ in metrics:
            w.writerow([label] + [x for c in ORDER for x in agg[c][key]])

    # Per-minute observations
    minute_rows = []
    for meta_path in sorted(glob.glob(os.path.join(results_dir, "*-meta.json"))):
        p = meta_path[: -len("-meta.json")]
        meta = json.load(open(meta_path))
        cw = json.load(open(p + "-cloudwatch.json"))
        k6m = k6_minutes(p)
        start = datetime.strptime(meta["workload_start_utc"], FMT).replace(tzinfo=timezone.utc)
        for i, m in enumerate(cw["minutes"]):
            t = datetime.strptime(m["minute_utc"], FMT).replace(tzinfo=timezone.utc)
            nxt = cw["minutes"][i + 1] if i + 1 < len(cw["minutes"]) else None
            km = k6m.get(m["minute_utc"], {})
            minute_rows.append({
                "test_id": meta["test_id"], "condition": meta["condition"], "trial": meta["trial"],
                "minute_utc": m["minute_utc"], "minute_pht": t.astimezone(PHT).strftime("%Y-%m-%d %H:%M"),
                "elapsed_min": round((t - start.replace(second=0)).total_seconds() / 60),
                "full_minute": m["full_minute"],
                "k6_tx_avg_ms": km.get("tx_avg"), "k6_tx_p95_ms": km.get("tx_p95"), "k6_tx_count": km.get("tx_n"),
                "cpu_pct": m["cpu_utilization_pct"],
                "cpu_next_minute_pct": nxt["cpu_utilization_pct"] if nxt else None,
                "mem_pct": m["mem_used_pct"], "http_requests": m["http_requests"],
                "http_5xx_rate_pct": m["http_5xx_rate_pct"],
                "synthetic_duration_ms": m["synthetic_duration_ms"],
                "synthetic_success_pct": m["synthetic_success_pct"],
            })
    with open(os.path.join(results_dir, "formal-minutes.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(minute_rows[0].keys()))
        w.writeheader()
        for r in minute_rows:
            w.writerow({k: ("" if v is None else v) for k, v in r.items()})

    full = [r for r in minute_rows if r["full_minute"]]
    corr = {
        "canary_vs_cpu": pearson([r["synthetic_duration_ms"] for r in full], [r["cpu_pct"] for r in full]),
        "canary_vs_cpu_next": pearson([r["synthetic_duration_ms"] for r in full], [r["cpu_next_minute_pct"] for r in full]),
        "k6tx_vs_cpu": pearson([r["k6_tx_avg_ms"] for r in full], [r["cpu_pct"] for r in full]),
        "k6tx_vs_cpu_next": pearson([r["k6_tx_avg_ms"] for r in full], [r["cpu_next_minute_pct"] for r in full]),
        "canary_vs_k6tx": pearson([r["synthetic_duration_ms"] for r in full], [r["k6_tx_avg_ms"] for r in full]),
        "canary_vs_mem": pearson([r["synthetic_duration_ms"] for r in full], [r["mem_pct"] for r in full]),
    }

    # Representative trial: smallest normalized distance to the condition mean
    rep = {}
    for c in ORDER:
        sel = [r for r in rows if r["condition"] == c]
        keys = ["tx_avg_ms", "cw_cpu_avg", "cw_syn_dur_avg", "tx_per_s"]
        def dist(r):
            d = 0.0
            for k in keys:
                m, sd, _ = agg[c][k]
                if m is not None and r[k] is not None:
                    d += ((r[k] - m) / (sd if sd else 1)) ** 2
            return math.sqrt(d)
        rep[c] = min(sel, key=dist)

    # Markdown report
    L = []
    L.append("# Formal trial analysis\n")
    L.append("## 1. Per-trial results\n")
    L.append("| Test ID | Window (UTC) | Iter | Tx OK % | Tx avg / p95 ms | HTTP avg / p95 ms | req/s | tx/s | CPU avg / max % | Mem avg / max % | 5xx max % | Canary avg / max ms | Canary OK min % | Credit min | Surplus max | Loadgen idle min % |")
    L.append("|" + "---|" * 16)
    for c in ORDER:
        for r in sorted([r for r in rows if r["condition"] == c], key=lambda r: r["trial"]):
            L.append(f"| {r['test_id']} | {r['workload_start_utc'][11:19]}–{r['workload_end_utc'][11:19]} | {f(r['iterations'], 0)} "
                     f"| {f(r['tx_success_pct'], 2)} | {f(r['tx_avg_ms'])} / {f(r['tx_p95_ms'])} | {f(r['http_avg_ms'])} / {f(r['http_p95_ms'])} "
                     f"| {f(r['req_per_s'])} | {f(r['tx_per_s'])} | {f(r['cw_cpu_avg'])} / {f(r['cw_cpu_max'])} "
                     f"| {f(r['cw_mem_avg'])} / {f(r['cw_mem_max'])} | {f(r['cw_5xx_rate_max'], 2)} "
                     f"| {f(r['cw_syn_dur_avg'], 0)} / {f(r['cw_syn_dur_max'], 0)} | {f(r['cw_syn_ok_min'], 0)} "
                     f"| {f(r['credit_balance_min'])} | {f(r['credit_surplus_max'])} | {f(r['loadgen_idle_min'])} |")

    L.append("\n## 2. Aggregated by workload condition (mean ± sample SD, n = 3 trials)\n")
    L.append("| Metric | Normal (10 VU) | Increased (25 VU) | Excessive (50 VU) |")
    L.append("|---|---|---|---|")
    for key, label, d in metrics:
        L.append(f"| {label} | " + " | ".join(ms(agg[c][key][0], agg[c][key][1], d) for c in ORDER) + " |")

    L.append("\n## 3. Synthetic transaction duration vs infrastructure (full minutes, all trials)\n")
    L.append("| Pair | Pearson r | n minutes |")
    L.append("|---|---|---|")
    labels = {
        "canary_vs_cpu": "Canary duration vs CPU (same minute)",
        "canary_vs_cpu_next": "Canary duration vs CPU (next minute)",
        "k6tx_vs_cpu": "k6 transaction duration vs CPU (same minute)",
        "k6tx_vs_cpu_next": "k6 transaction duration vs CPU (next minute)",
        "canary_vs_k6tx": "Canary duration vs k6 transaction duration",
        "canary_vs_mem": "Canary duration vs memory",
    }
    for k, lab in labels.items():
        r_, n = corr[k]
        L.append(f"| {lab} | {f(r_, 3)} | {n} |")

    L.append("\nPer-minute means by condition (full minutes):\n")
    L.append("| Condition | k6 tx avg ms | Canary ms (mean / max) | CPU % | Mem % | Requests/min |")
    L.append("|---|---|---|---|---|---|")
    for c in ORDER:
        sel = [r for r in full if r["condition"] == c]
        cd = [r["synthetic_duration_ms"] for r in sel if r["synthetic_duration_ms"] is not None]
        L.append(f"| {c} | {f(mean_sd([r['k6_tx_avg_ms'] for r in sel])[0])} | {f(statistics.mean(cd), 0)} / {f(max(cd), 0)} "
                 f"| {f(mean_sd([r['cpu_pct'] for r in sel])[0])} | {f(mean_sd([r['mem_pct'] for r in sel])[0])} "
                 f"| {f(mean_sd([r['http_requests'] for r in sel])[0], 0)} |")

    L.append("\n## 4. Representative trials (closest to condition mean on tx duration, CPU, canary duration, throughput)\n")
    L.append("| Condition | Trial ID | Workload UTC | Screenshot range UTC | Screenshot range PHT (UTC+8) |")
    L.append("|---|---|---|---|---|")
    for c in ORDER:
        r = rep[c]
        s = datetime.strptime(r["workload_start_utc"], FMT).replace(tzinfo=timezone.utc)
        e = datetime.strptime(r["workload_end_utc"], FMT).replace(tzinfo=timezone.utc)
        s2, e2 = (s - timedelta(minutes=5)).replace(second=0), (e + timedelta(minutes=6)).replace(second=0)
        L.append(f"| {c} | {r['test_id']} | {s:%H:%M:%S}–{e:%H:%M:%S} | {s2:%Y-%m-%d %H:%M}–{e2:%H:%M} "
                 f"| {s2.astimezone(PHT):%Y-%m-%d %H:%M}–{e2.astimezone(PHT):%H:%M} |")

    open(os.path.join(results_dir, "formal-analysis.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1])
