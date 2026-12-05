#!/usr/bin/env python3
"""Collect CloudWatch metrics aligned to one run's actual workload window.

Usage: collect_cloudwatch.py <path-prefix>
       Needs <prefix>-meta.json with workload_start_utc / workload_end_utc
       (see finalize_meta.py).

Writes:
  <prefix>-cloudwatch.json  raw series, per-minute grid, credit periods, completeness
  <prefix>-cloudwatch.csv   one row per minute of the workload window

Rules:
  - Each 1-minute datapoint at time T covers [T, T+60s). Minutes are listed from
    the minute containing the workload start to the minute containing the end.
    Edge minutes that are only partly inside the window are flagged full_minute=0.
  - Missing datapoints stay empty. They are never replaced with 0 or 100.
  - HTTP 5xx error rate per minute = 100 * Http5xxCount / HttpRequestCount.
    It is empty when HttpRequestCount is missing or 0, or when Http5xxCount is
    missing (the 5xx filter publishes 0 whenever log events arrive).
  - CPU credit metrics are 5-minute values. All periods from 10 minutes before
    to 10 minutes after the window are kept, with an overlap flag.

Run it at least 5 minutes after the workload ends so delayed datapoints arrive.
"""
import csv
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import os

# Set these for your environment (see README "Required configuration values").
PROFILE = os.environ.get("AWS_PROFILE_NAME", "YOUR_AWS_PROFILE")
REGION = os.environ.get("AWS_REGION_NAME", "ap-southeast-1")
INSTANCE = os.environ.get("EC2_INSTANCE_ID", "YOUR_EC2_INSTANCE_ID")
CANARY = os.environ.get("CANARY_NAME", "mcq-exam-workflow")
SETTLE_MINUTES = 5

FMT = "%Y-%m-%dT%H:%M:%SZ"


def parse(ts):
    return datetime.strptime(ts, FMT).replace(tzinfo=timezone.utc)


def stat(id_, ns, name, stat_, period, dims=None):
    metric = {"Namespace": ns, "MetricName": name}
    if dims:
        metric["Dimensions"] = [{"Name": k, "Value": v} for k, v in dims.items()]
    return {"Id": id_, "MetricStat": {"Metric": metric, "Period": period, "Stat": stat_}, "ReturnData": True}


def get_metric_data(queries, start, end):
    cmd = [
        "aws", "--profile", PROFILE, "--region", REGION, "cloudwatch", "get-metric-data",
        "--metric-data-queries", json.dumps(queries),
        "--start-time", start.strftime(FMT), "--end-time", end.strftime(FMT),
        "--scan-by", "TimestampAscending", "--output", "json",
    ]
    out = json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout)
    series = {}
    for r in out["MetricDataResults"]:
        series[r["Id"]] = {
            "status": r.get("StatusCode"),
            "points": {parse(t.replace("+00:00", "Z")).strftime(FMT): v
                       for t, v in zip(r["Timestamps"], r["Values"])},
        }
    return series


def main(prefix):
    meta = json.load(open(prefix + "-meta.json"))
    w_start = parse(meta["workload_start_utc"])
    w_end = parse(meta["workload_end_utc"])
    now = datetime.now(timezone.utc)

    m_first = w_start.replace(second=0)
    m_last = w_end.replace(second=0)
    q_end = m_last + timedelta(minutes=1)

    ec2 = {"InstanceId": INSTANCE}
    can = {"CanaryName": CANARY}
    one_min = get_metric_data([
        stat("cpu", "AWS/EC2", "CPUUtilization", "Average", 60, ec2),
        stat("mem", "CWAgent", "mem_used_percent", "Average", 60, ec2),
        stat("err5xx", "VibeCodingReliability", "Http5xxCount", "Sum", 60),
        stat("req", "VibeCodingReliability", "HttpRequestCount", "Sum", 60),
        stat("syn_dur", "CloudWatchSynthetics", "Duration", "Average", 60, can),
        stat("syn_ok", "CloudWatchSynthetics", "SuccessPercent", "Average", 60, can),
    ], m_first, q_end)

    c_start = (w_start - timedelta(minutes=10)).replace(second=0)
    c_start -= timedelta(minutes=c_start.minute % 5)  # align to 5-minute boundaries
    c_end = w_end + timedelta(minutes=10)
    credits = get_metric_data([
        stat("credit_balance", "AWS/EC2", "CPUCreditBalance", "Minimum", 300, ec2),
        stat("credit_surplus", "AWS/EC2", "CPUSurplusCreditBalance", "Maximum", 300, ec2),
        stat("credit_surplus_charged", "AWS/EC2", "CPUSurplusCreditsCharged", "Sum", 300, ec2),
    ], c_start, c_end)

    def v(key, t):
        return one_min[key]["points"].get(t)

    minutes = []
    t = m_first
    while t <= m_last:
        k = t.strftime(FMT)
        req, err = v("req", k), v("err5xx", k)
        rate = None
        if req is not None and req > 0 and err is not None:
            rate = 100.0 * err / req
        minutes.append({
            "minute_utc": k,
            "full_minute": int(t >= w_start and t + timedelta(minutes=1) <= w_end + timedelta(seconds=1)),
            "cpu_utilization_pct": v("cpu", k),
            "mem_used_pct": v("mem", k),
            "http_requests": req,
            "http_5xx": err,
            "http_5xx_rate_pct": rate,
            "synthetic_duration_ms": v("syn_dur", k),
            "synthetic_success_pct": v("syn_ok", k),
        })
        t += timedelta(minutes=1)

    credit_periods = []
    keys = sorted(set().union(*[set(s["points"]) for s in credits.values()]))
    for k in keys:
        p0 = parse(k)
        credit_periods.append({
            "period_start_utc": k,
            "overlaps_workload": int(p0 < w_end and p0 + timedelta(minutes=5) > w_start),
            "credit_balance_min": credits["credit_balance"]["points"].get(k),
            "surplus_balance_max": credits["credit_surplus"]["points"].get(k),
            "surplus_charged_sum": credits["credit_surplus_charged"]["points"].get(k),
        })

    fields = [f for f in minutes[0] if f not in ("minute_utc", "full_minute")] if minutes else []
    completeness = {f: {"present": sum(1 for m in minutes if m[f] is not None), "expected": len(minutes)}
                    for f in fields}
    settled = now >= w_end + timedelta(minutes=SETTLE_MINUTES)

    result = {
        "test_id": meta.get("test_id"),
        "workload_start_utc": meta["workload_start_utc"],
        "workload_end_utc": meta["workload_end_utc"],
        "collected_utc": now.strftime(FMT),
        "settled": settled,
        "minutes": minutes,
        "completeness": completeness,
        "credit_periods": credit_periods,
        "raw": {"one_minute": one_min, "credits": credits},
    }
    json.dump(result, open(prefix + "-cloudwatch.json", "w"), indent=1)

    with open(prefix + "-cloudwatch.csv", "w", newline="") as f:
        if minutes:
            w = csv.DictWriter(f, fieldnames=list(minutes[0].keys()))
            w.writeheader()
            for m in minutes:
                w.writerow({k: ("" if val is None else val) for k, val in m.items()})

    missing = {k: c for k, c in completeness.items() if c["present"] < c["expected"]}
    print(f"{meta.get('test_id')}: {len(minutes)} minutes, credit periods {len(credit_periods)}")
    if not settled:
        print(f"  WARNING: collected less than {SETTLE_MINUTES} min after workload end; re-run later")
    for k, c in missing.items():
        print(f"  missing datapoints: {k} {c['present']}/{c['expected']}")


if __name__ == "__main__":
    main(sys.argv[1])
