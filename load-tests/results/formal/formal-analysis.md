# Formal trial analysis

## 1. Per-trial results

| Test ID | Window (UTC) | Iter | Tx OK % | Tx avg / p95 ms | HTTP avg / p95 ms | req/s | tx/s | CPU avg / max % | Mem avg / max % | 5xx max % | Canary avg / max ms | Canary OK min % | Credit min | Surplus max | Loadgen idle min % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| normal-t1-10vu-20261204T161236Z | 16:12:45–16:22:46 | 5326 | 100.00 | 124.7 / 245.0 | 62.0 / 140.2 | 17.7 | 8.9 | 27.3 / 28.8 | 21.4 / 22.0 | 0.00 | 81 / 138 | 100 | 152.8 | 0.0 | 35.7 |
| normal-t2-10vu-20261204T171331Z | 17:13:33–17:23:34 | 5428 | 100.00 | 104.2 / 242.0 | 51.8 / 126.7 | 18.1 | 9.0 | 28.9 / 30.9 | 24.1 / 24.2 | 0.00 | 63 / 93 | 100 | 137.1 | 0.0 | 37.1 |
| normal-t3-10vu-20261204T181551Z | 18:15:54–18:25:55 | 5341 | 100.00 | 121.6 / 261.0 | 60.3 / 130.1 | 17.8 | 8.9 | 31.6 / 35.3 | 26.7 / 26.9 | 0.00 | 115 / 486 | 100 | 119.1 | 0.0 | 32.2 |
| increased-t1-25vu-20261204T163513Z | 16:35:15–16:45:16 | 12013 | 100.00 | 247.7 / 535.0 | 123.5 / 287.5 | 40.0 | 20.0 | 68.2 / 75.4 | 22.1 / 22.9 | 0.00 | 130 / 316 | 100 | 147.6 | 0.0 | 32.8 |
| increased-t2-25vu-20261204T173442Z | 17:34:45–17:44:46 | 12090 | 100.00 | 240.2 / 485.5 | 119.8 / 238.2 | 40.2 | 20.1 | 72.5 / 78.1 | 24.6 / 25.1 | 0.00 | 199 / 313 | 100 | 134.3 | 0.0 | 19.7 |
| increased-t3-25vu-20261204T183416Z | 18:34:19–18:44:20 | 11582 | 100.00 | 294.0 / 593.9 | 146.7 / 285.0 | 38.5 | 19.3 | 79.4 / 81.6 | 26.9 / 27.3 | 0.00 | 147 / 285 | 100 | 114.6 | 0.0 | 33.3 |
| excessive-t1-50vu-20261204T165516Z | 16:55:26–17:05:28 | 15630 | 100.00 | 919.5 / 1094.0 | 459.4 / 558.0 | 51.9 | 25.9 | 100.0 / 100.0 | 24.9 / 25.7 | 0.00 | 1209 / 5084 | 100 | 135.4 | 0.0 | 26.2 |
| excessive-t2-50vu-20261204T175745Z | 17:57:55–18:07:57 | 14490 | 100.00 | 1071.0 / 1097.0 | 535.1 / 566.8 | 48.1 | 24.0 | 95.2 / 100.0 | 27.0 / 27.7 | 0.00 | 765 / 949 | 100 | 122.3 | 0.0 | 34.8 |
| excessive-t3-50vu-20261204T185145Z | 18:51:47–19:01:51 | 14016 | 99.99 | 1142.6 / 1098.3 | 571.0 / 570.9 | 46.4 | 23.2 | 96.5 / 100.0 | 28.5 / 29.1 | 0.00 | 1960 / 12067 | 100 | 99.1 | 0.0 | 48.7 |

## 2. Aggregated by workload condition (mean ± sample SD, n = 3 trials)

| Metric | Normal (10 VU) | Increased (25 VU) | Excessive (50 VU) |
|---|---|---|---|
| Iterations | 5365 ± 55 | 11895 ± 274 | 14712 ± 830 |
| Transaction success (%) | 100.00 ± 0.00 | 100.00 ± 0.00 | 100.00 ± 0.00 |
| Transaction duration avg (ms) | 116.8 ± 11.0 | 260.6 ± 29.2 | 1044.4 ± 113.9 |
| Transaction duration p95 (ms) | 249.3 ± 10.2 | 538.2 ± 54.3 | 1096.4 ± 2.2 |
| HTTP response time avg (ms) | 58.0 ± 5.5 | 130.0 ± 14.5 | 521.8 ± 57.0 |
| HTTP response time p95 (ms) | 132.4 ± 7.0 | 270.2 ± 27.8 | 565.3 ± 6.6 |
| HTTP 5xx rate, k6 (%) | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Throughput (req/s) | 17.9 ± 0.2 | 39.6 ± 0.9 | 48.8 ± 2.8 |
| Throughput (tx/s) | 8.9 ± 0.1 | 19.8 ± 0.4 | 24.4 ± 1.4 |
| CPU utilization avg (%) | 29.2 ± 2.2 | 73.4 ± 5.7 | 97.2 ± 2.5 |
| CPU utilization max (%) | 31.7 ± 3.3 | 78.4 ± 3.1 | 100.0 ± 0.0 |
| Memory utilization avg (%) | 24.1 ± 2.6 | 24.5 ± 2.4 | 26.8 ± 1.8 |
| Memory utilization max (%) | 24.4 ± 2.5 | 25.1 ± 2.2 | 27.5 ± 1.7 |
| HTTP 5xx error rate max, CloudWatch (%) | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Synthetic transaction duration avg (ms) | 86 ± 26 | 159 ± 36 | 1311 ± 604 |
| Synthetic transaction duration max (ms) | 239 ± 215 | 305 ± 17 | 6033 ± 5619 |
| Synthetic success rate avg (%) | 100.0 ± 0.0 | 100.0 ± 0.0 | 100.0 ± 0.0 |
| Synthetic success rate min (%) | 100.0 ± 0.0 | 100.0 ± 0.0 | 100.0 ± 0.0 |
| CPU credit balance min | 136.3 ± 16.9 | 132.2 ± 16.6 | 118.9 ± 18.4 |
| CPU surplus credit balance max | 0.0 ± 0.0 | 0.0 ± 0.0 | 0.0 ± 0.0 |
| Load generator CPU idle min (%) | 35.0 ± 2.6 | 28.6 ± 7.7 | 36.6 ± 11.3 |
| k6 process CPU max (%) | 9.3 ± 0.8 | 16.6 ± 0.9 | 21.1 ± 1.3 |

## 3. Synthetic transaction duration vs infrastructure (full minutes, all trials)

| Pair | Pearson r | n minutes |
|---|---|---|
| Canary duration vs CPU (same minute) | 0.323 | 81 |
| Canary duration vs CPU (next minute) | 0.321 | 81 |
| k6 transaction duration vs CPU (same minute) | 0.822 | 81 |
| k6 transaction duration vs CPU (next minute) | 0.850 | 81 |
| Canary duration vs k6 transaction duration | 0.408 | 81 |
| Canary duration vs memory | 0.257 | 81 |

Per-minute means by condition (full minutes):

| Condition | k6 tx avg ms | Canary ms (mean / max) | CPU % | Mem % | Requests/min |
|---|---|---|---|---|---|
| normal | 115.7 | 86 / 486 | 29.2 | 24.1 | 1076 |
| increased | 255.6 | 159 / 316 | 73.4 | 24.5 | 2389 |
| excessive | 1042.3 | 1311 / 12067 | 97.2 | 26.8 | 2944 |

## 4. Representative trials (closest to condition mean on tx duration, CPU, canary duration, throughput)

| Condition | Trial ID | Workload UTC | Screenshot range UTC | Screenshot range PHT (UTC+8) |
|---|---|---|---|---|
| normal | normal-t1-10vu-20261204T161236Z | 16:12:45–16:22:46 | 2026-12-04 16:07–16:28 | 2026-12-05 00:07–00:28 |
| increased | increased-t1-25vu-20261204T163513Z | 16:35:15–16:45:16 | 2026-12-04 16:30–16:51 | 2026-12-05 00:30–00:51 |
| excessive | excessive-t2-50vu-20261204T175745Z | 17:57:55–18:07:57 | 2026-12-04 17:52–18:13 | 2026-12-05 01:52–02:13 |

## 5. Anomalies and limitations

### Anomalies observed

| # | Trial / time (UTC) | Observation | Evidence | Impact |
|---|---|---|---|---|
| A1 | excessive-t3, 18:59:32 | 1 failed transaction of 14,016: `POST /exam/submit` returned status 0, `EOF` (connection closed without response) | k6 CSV `transactions_failed` reason `post_status_0`, error code 1000. No entry in Apache error log, PHP-FPM log or Laravel log; all 121 POSTs Apache logged in 18:59:30–35 returned 200 | Transaction success 99.99% for this trial. Not visible in CloudWatch 5xx rate, because no 5xx was logged. Treated as a connection-level event, root cause not determined |
| A2 | All excessive trials | Long tail: 3.5–4.5% of transactions took 3–21 s, spread evenly over every minute (not a warm-up effect) | Raw CSV: 650 / 551 / 548 requests over 3 s in k6; Apache `%D` shows 649 / 551 / 549 over 3 s for the same windows. Time is in `http_req_waiting`; `http_req_connecting` exceeded 1 s once per trial | Real server-side queueing under CPU saturation. It makes mean transaction duration (≈1,044 ms) close to or above p95 (≈1,096 ms), so report p99 and max as well |
| A3 | excessive-t1 16:58, excessive-t3 | Canary spikes of 5,084 ms and 12,067 ms while canary success stayed 100% | `cloudwatch.csv` per-minute `synthetic_duration_ms` | Single canary runs that hit the A2 tail. Explains the large SD of canary duration in the excessive condition |
| A4 | First full minute of excessive-t2 (17:58) and partial first minutes | EC2 `CPUUtilization` reads lower than the request load in the same minute (56.5% at 3,175 requests/min) | `cloudwatch.csv`; k6 vs CPU correlation is higher with next-minute CPU (r = 0.850) than same-minute CPU (r = 0.822) | EC2 CPU datapoints appear to trail the log-based metrics by up to about one minute. Compare series with a ±1 minute tolerance |
| A5 | Across the session | Carry-over between trials: idle PHP-FPM processes rose from 7 to 36; normal-condition memory rose 22.0% → 24.2% → 26.9%; increased-condition CPU rose 68% → 73% → 79%; excessive throughput fell 25.9 → 24.0 → 23.2 tx/s | `ps` on server, per-trial table | The rotation keeps this drift from favouring one condition, but trial 3 of each condition ran on a "warmer", more loaded server than trial 1 |
| A6 | 16:12–19:02 | 8 external requests from internet scanners (`/index.php`, `/`, `/webapi/query.cgi`), statuses 200 / 400 / 404 | Apache access log | Negligible (8 of ≈200,000 requests); none were 5xx |
| A7 | increased-t2, 17:37:59 | Load generator CPU idle dipped to 19.7% for one 3 s sample | `loadgen.csv` | k6 process at 8% CPU at that moment; no effect on results |

### Limitations

1. **Error rate and success rate do not vary between conditions.** All conditions had 0% HTTP 5xx and 100% canary success; k6 success was 100% except one connection-level failure. Degradation shows in response time, CPU and throughput only. This was accepted as sufficient for the research objectives.
2. **Single load generator over the internet.** k6 ran on one Apple M1 laptop over a WAN path to Singapore. The network adds a roughly constant 18–26 ms per request (k6 waiting minus Apache server time), and its stability was not independently measured.
3. **Load generator memory pressure.** The laptop had about 60–110 MB free RAM and 11–12.9 GB of swap in use during all trials. k6 CPU stayed at or below about 23% and the k6-vs-Apache timing comparison shows no added latency, but the environment was not clean.
4. **Burstable instance.** t3.small in unlimited mode. Credit balance fell from about 153 to 99 over the session; surplus credits stayed at 0, so there was no throttling or surplus charge, but results reflect burst-credit operation.
5. **Canary sampling.** One canary run per minute gives about 9 samples per trial. Canary duration is noisy (it can hit the A2 tail) and correlates only weakly with CPU per minute (r ≈ 0.32), while k6's per-minute transaction duration, based on thousands of samples, correlates strongly (r ≈ 0.82–0.85).
6. **CloudWatch granularity and alignment.** CloudWatch values are 1-minute aggregates; only full minutes are used. The EC2 CPU metric appears to lag log-derived metrics by up to a minute (A4).
7. **Order and carry-over effects.** The application, PHP-FPM and PostgreSQL were not restarted between trials (by design, no configuration changes). See A5.
8. **Three trials per condition.** Standard deviations are from n = 3 and should be read as indicative.
9. **Data retention.** CloudWatch keeps 1-minute datapoints for 15 days and then rolls them up to 5 minutes. The Apache log group and canary artifacts expire after 7 days. All values used here are saved locally in each trial's `cloudwatch.json` / `.csv`, but dashboard screenshots at 1-minute resolution must be taken before about 2026-12-19.
