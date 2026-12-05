# Service Degradation Detection in Vibe Coding Using Synthetic Transactions and Infrastructure Metrics

Supporting artifact for an academic case study. It contains the application under test, its AWS deployment, the Amazon CloudWatch monitoring, the k6 workload tests, all experimental evidence, and the analysis.

## Overview

A small Laravel multiple-choice examination application was built with an AI coding assistant (vibe coding, Kiro IDE spec workflow) and deployed on one Amazon EC2 instance. The study asks whether service degradation under increasing load can be detected with:

- **synthetic transactions**: a CloudWatch Synthetics canary that runs the full examination workflow every minute, and
- **infrastructure metrics**: EC2 CPU utilization and CloudWatch Agent memory utilization,

together with an application error rate derived from Apache access logs.

Five research metrics were collected: CPU utilization, memory utilization, HTTP 5xx error rate, synthetic transaction duration and synthetic transaction success rate. Three workload conditions (normal, increased, excessive) were each run three times with k6.

The application scope is fixed to three functions: retrieve predefined questions, submit answers, calculate and show the score. There is no authentication, administration, timer or reporting.

## Architecture

```
        k6 load generator (laptop)              CloudWatch Synthetics canary (1/min)
                    │  HTTP :80                              │  HTTP :80
                    ▼                                        ▼
┌──────────────────────── EC2 t3.small, Amazon Linux 2023, ap-southeast-1 ────────────────────────┐
│  Apache 2.4 (event MPM)  ──FastCGI (unix socket)──▶  PHP-FPM 8.2  ──▶  Laravel 10 + Blade       │
│   │ access log "%t %m %U %>s %D"                                          │                     │
│   ▼                                                                       ▼                     │
│  CloudWatch Agent  (mem_used_percent 60 s, ships access log)        PostgreSQL 16 (localhost)   │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
                    │                                        │
                    ▼                                        ▼
   CloudWatch Logs → metric filters (requests, 5xx)    CloudWatch metrics (CPU 1-min, memory,
                                                        canary Duration / SuccessPercent)
                                     └──────────▶  CloudWatch dashboard (5 research metrics)
```

## Technology stack

| Layer | Technology |
|---|---|
| Application | Laravel 10.50.5, Laravel Blade, PHP 8.2.36 (PHP-FPM) |
| Database | PostgreSQL 16.16 |
| Web server | Apache HTTP Server 2.4.71 (event MPM, `proxy_fcgi`) |
| OS / compute | Amazon Linux 2023, Amazon EC2 `t3.small` |
| Monitoring | Amazon CloudWatch (EC2 detailed monitoring, CloudWatch Agent 1.300073.2, CloudWatch Logs metric filters, CloudWatch Synthetics `syn-nodejs-5.5`, dashboard) |
| Workload | Grafana k6 v2.4.0 |
| Analysis | Python 3 (standard library only) |

## Experimental environment

| Item | Value |
|---|---|
| Region | `ap-southeast-1` (Singapore), AZ `ap-southeast-1a` |
| Instance | 1 × `t3.small` (2 vCPU, 2 GiB), x86_64, unlimited CPU credit mode, detailed monitoring on |
| AMI | `al2023-ami-2023.12.20261127.0-kernel-6.18-x86_64` |
| Storage | 20 GiB gp3 |
| PHP-FPM | Package defaults: `pm = dynamic`, `pm.max_children = 50` |
| PostgreSQL | Package defaults: `max_connections = 100`, `listen_addresses = localhost` |
| Load generator | Apple M1 laptop (8 cores, 8 GB RAM), k6 v2.4.0, over the public internet to Singapore |
| Canary | `rate(1 minute)`, 60 s timeout, 20 s request timeout |

Details are in [`deploy/README.md`](deploy/README.md).

## Repository structure

```
.
├── README.md                     this file
├── mcq-exam-app/                 Laravel application (source, migrations, seeders, Blade views, tests)
├── deploy/
│   ├── README.md                 infrastructure specification and deployment procedure
│   ├── scripts/                  01–04: packages, PostgreSQL, application, Apache/PHP-FPM
│   └── config/                   Apache vhost, php-fpm pool, pg_hba, production .env template
├── monitoring/
│   ├── README.md                 metric definitions, intervals, error-rate formula, IAM
│   ├── canary/nodejs/node_modules/canary.js   Synthetics canary
│   ├── cloudwatch-agent/         agent configuration
│   ├── cloudwatch-logs/          metric filters, log group retention
│   ├── cloudwatch-dashboard/     dashboard definition
│   ├── synthetics/  iam/  s3/    canary settings, IAM policies, artifact bucket settings
│   └── scripts/setup-monitoring.sh
├── load-tests/
│   ├── README.md                 k6 usage, trial procedure, analysis commands
│   ├── exam-workload.js          k6 workload script
│   ├── tools/                    run_trial, readiness_check, finalize_meta, collect_cloudwatch, summarize, analyze_formal
│   ├── preliminary/run-level.sh  runner used for the preliminary levels
│   └── results/                  smoke, verification, preliminary and formal evidence
├── docs/
│   ├── evidence-and-sanitization.md   evidence inventory, redactions, exclusions
│   └── evidence-manifest.csv          SHA-256 and transformation for every evidence file
└── .kiro/                        vibe-coding artifacts: spec (requirements, design, tasks) and steering
```

## Required configuration values

| Value | Used by | Placeholder |
|---|---|---|
| Public base URL of the instance | k6, canary, readiness check, deployment | `http://YOUR_EC2_PUBLIC_IP` (`TARGET_URL`, `PUBLIC_URL`) |
| SSH host alias for `ec2-user` | deployment, monitoring setup, readiness check | `YOUR_SSH_HOST` (`SSH_HOST`) |
| AWS CLI profile | monitoring setup, CloudWatch collection | `YOUR_AWS_PROFILE` (`AWS_PROFILE_NAME`) |
| AWS account ID | monitoring setup (IAM ARNs, bucket name) | `YOUR_AWS_ACCOUNT_ID` (`AWS_ACCOUNT_ID`) |
| EC2 instance ID | monitoring setup, dashboard, CloudWatch collection | `YOUR_EC2_INSTANCE_ID` (`EC2_INSTANCE_ID`) |
| Canary artifact bucket | monitoring setup | `YOUR_S3_BUCKET_NAME` (`S3_BUCKET_NAME`, optional) |
| Database password, `APP_KEY` | generated on the server by the deployment scripts | `YOUR_DATABASE_PASSWORD`, `YOUR_APPLICATION_KEY` |

The region is fixed to `ap-southeast-1` in the study and can be overridden with `AWS_REGION_NAME`.

## Reproducing the experiment

1. **Deploy the application.** Follow [`deploy/README.md`](deploy/README.md): provision the instance, run `deploy/scripts/01`–`04`, then check that `GET /exam` returns 200.
2. **Set up monitoring.** Run `monitoring/scripts/setup-monitoring.sh` with the values above. Wait until the canary passes and all five dashboard widgets show data. See [`monitoring/README.md`](monitoring/README.md).
3. **Smoke test.** Run 1 VU for 30 s and confirm 100% `transaction_success` (see [`load-tests/README.md`](load-tests/README.md)).
4. **Preliminary levels (optional).** The study ran 10, 25 and 50 VU for 3 min each to choose the formal levels and stopped at 50 VU once CPU saturated.
5. **Formal trials.** Use 10, 25 and 50 VU, 10 min each, 1 s think time, 3 trials per condition, in rotation (normal → increased → excessive, three rounds). Before each trial run `tools/readiness_check.sh`, then `tools/run_trial.sh <condition> <trial> <vus> 10m 1`. The runner waits 5 min for recovery and delayed datapoints and then collects CloudWatch data for the exact workload window.
6. **Analysis.** Run `tools/summarize.py` and `tools/analyze_formal.py` (commands in `load-tests/README.md`).

Run trials one at a time and close any live k6 dashboard tab (k6 will not exit while one is connected). Results will differ in absolute terms with a different load generator, network path or AMI.

## Synthetic transaction workflow

The canary and every k6 iteration run the same workflow:

1. `GET /exam` returns 200, sets a Laravel session cookie, and contains a CSRF token and exactly 10 questions × 4 options.
2. Answers are built from a fixed answer key that mirrors the seeder.
3. `POST /exam/submit` with the session cookie and `_token` returns 200.
4. The result is exactly `10 out of 10`.

A failed check marks the run as failed. k6 additionally clears cookies at the start of each iteration (a new examinee) and measures `transaction_duration` as GET + POST time, excluding the 1 s think time.

## Data collection and analysis

- **k6** writes a summary JSON, a timestamped metrics CSV, a standalone HTML report and console output per run.
- **`finalize_meta.py`** sets the workload window from the first and last request in the CSV, not from process start and exit.
- **`collect_cloudwatch.py`** queries CloudWatch for that window:
  - 1-minute CPU, memory, request count, 5xx count, canary duration and success;
  - 5-minute CPU credit balance and surplus.
  - Only minutes entirely inside the window are used for statistics. Missing datapoints stay empty, and the 5xx rate is empty when there is no request count.
- **`summarize.py`** builds the per-trial table. **`analyze_formal.py`** computes per-condition mean and sample standard deviation (n = 3), per-minute observations, Pearson correlations, and picks the trial closest to each condition mean.

Results: [`load-tests/results/formal/formal-analysis.md`](load-tests/results/formal/formal-analysis.md).

## Summary of findings

Formal trials, mean ± sample SD over 3 trials per condition:

| Metric | Normal (10 VU) | Increased (25 VU) | Excessive (50 VU) |
|---|---|---|---|
| k6 transaction duration avg (ms) | 116.8 ± 11.0 | 260.6 ± 29.2 | 1044.4 ± 113.9 |
| k6 transaction duration p95 (ms) | 249.3 ± 10.2 | 538.2 ± 54.3 | 1096.4 ± 2.2 |
| HTTP response time avg (ms) | 58.0 ± 5.5 | 130.0 ± 14.5 | 521.8 ± 57.0 |
| Throughput (transactions/s) | 8.9 ± 0.1 | 19.8 ± 0.4 | 24.4 ± 1.4 |
| CPU utilization avg (%) | 29.2 ± 2.2 | 73.4 ± 5.7 | 97.2 ± 2.5 |
| Memory utilization avg (%) | 24.1 ± 2.6 | 24.5 ± 2.4 | 26.8 ± 1.8 |
| HTTP 5xx error rate (%) | 0 | 0 | 0 |
| Synthetic transaction duration avg (ms) | 86 ± 26 | 159 ± 36 | 1311 ± 604 |
| Synthetic transaction success rate (%) | 100 | 100 | 100 |
| k6 transaction success (%) | 100 | 100 | 100.00 (1 failure in 44,136) |

- **Degradation shows in duration, CPU and throughput.** From normal to excessive, mean synthetic transaction duration rose about 15×, k6 transaction duration about 9×, and CPU went from 29% to 97%. Throughput stopped scaling with load: 50 VU gave 24.4 tx/s against 19.8 tx/s at 25 VU.
- **Errors and success did not change.** HTTP 5xx stayed at 0% and canary success at 100% in every condition. The only failed transaction was one connection-level `EOF` in `excessive-t3`, with no server-side error logged.
- **Memory barely moved** (24–27%) and did not track load.
- **Per minute,** k6 transaction duration correlated strongly with CPU (r = 0.82 same minute, 0.85 next minute; 81 full minutes). Canary duration, with one sample per minute, correlated weakly (r ≈ 0.32).
- **Slow tail under excessive load:** 3.5–4.5% of transactions took 3–21 s in every minute. Apache's server-side timing confirms the same counts, so this is server queueing, not the load generator.

Anomalies, such as the EC2 CPU metric trailing log-based metrics by up to a minute, and carry-over between trials are documented in `formal-analysis.md` section 5.

## Practical monitoring guide

These observations come from this setup (one t3.small, one canary, this workload). They are not general thresholds.

- **Don't rely on availability metrics alone.** Under CPU saturation the service kept returning 200, so 5xx rate and canary success stayed flat while response time grew about 9–15×. Alert on synthetic transaction duration and CPU as well.
- **Smooth canary duration.** With one run per minute, single slow runs (5–12 s) appear under load. Use several datapoints, for example the average or maximum over 5 minutes, before alerting.
- **Read CPU and duration together.** Sustained CPU around 70–80% went with roughly 2× transaction duration; near 100% went with roughly 9× and a multi-second tail.
- **Allow about ±1 minute** when lining up EC2 CPU with log-based or synthetic metrics.
- **Treat a missing datapoint as unknown.** The error-rate formula on a dashboard should not turn "no data" into "0% errors" during analysis.
- **Watch CPU credits on burstable instances.** In unlimited mode credits fell from about 153 to 99 over the session without surplus charges. In standard mode the instance would have been throttled.
- **Memory utilization was not a useful degradation signal** for this application.

## Limitations

- Error rate and success rate did not vary between conditions; degradation is shown by latency, CPU and throughput only.
- One load generator on a laptop over the internet. The network adds roughly 18–26 ms per request, and the laptop was under memory pressure (about 60–110 MB free RAM, 11–13 GB swap). k6 CPU stayed at or below about 23%, and Apache timing confirmed no added latency.
- Burstable `t3.small` in unlimited credit mode.
- One canary run per minute gives about 9 samples per trial.
- CloudWatch 1-minute granularity. EC2 CPU appears to lag log-derived metrics by up to a minute.
- No restarts between trials. Idle PHP-FPM workers grew from 7 to 36 and later trials ran on a warmer server; the rotation spreads this across conditions.
- n = 3 trials per condition; standard deviations are indicative.
- Internet scanners sent 8 requests during the session (none 5xx).

## Evidence

- All nine formal trials, the preliminary levels, the smoke test and the tooling verification run are in `load-tests/results/`.
- Every evidence file is listed with its SHA-256 in [`docs/evidence-manifest.csv`](docs/evidence-manifest.csv).
- Redactions and exclusions are described in [`docs/evidence-and-sanitization.md`](docs/evidence-and-sanitization.md). No measurement was changed; the published evidence reproduces the published tables byte for byte.
- Raw metrics CSVs are gzip-compressed. Run `find load-tests/results -name '*-metrics.csv.gz' -exec gunzip -k {} +` before re-running the analysis.

## AWS costs and cleanup

These resources incur charges while they exist:

- **EC2 and EBS:** the `t3.small` instance and its 20 GiB gp3 volume.
- **CPU credits:** surplus credits in unlimited mode.
- **CloudWatch:**
  - EC2 detailed monitoring;
  - custom metrics: `mem_used_percent`, and `HttpRequestCount` / `Http5xxCount` from the metric filters;
  - log ingestion and storage;
  - dashboard;
  - Synthetics canary runs: about 43,200 runs per month at 1 per minute, plus the Lambda executions behind them.
- **S3:** artifact storage.

Check current prices on the AWS pricing pages. Cleanup, in this order (replace the placeholders):

```bash
P="--profile YOUR_AWS_PROFILE --region ap-southeast-1"
aws $P synthetics stop-canary --name mcq-exam-workflow
aws $P synthetics delete-canary --name mcq-exam-workflow          # add --delete-lambda if your CLI supports it
aws $P lambda list-functions --query "Functions[?starts_with(FunctionName,'cwsyn-mcq-exam-workflow')].FunctionName"   # delete any left over
aws $P s3 rm s3://YOUR_S3_BUCKET_NAME --recursive && aws $P s3api delete-bucket --bucket YOUR_S3_BUCKET_NAME
aws $P cloudwatch delete-dashboards --dashboard-names vibe-coding-reliability
aws $P logs delete-log-group --log-group-name /vibe-coding-reliability/apache-access   # also removes its metric filters
aws $P logs describe-log-groups --log-group-name-prefix /aws/lambda/cwsyn-mcq-exam-workflow   # delete the canary log group listed
aws $P iam delete-role-policy --role-name vibe-coding-reliability-canary-role --policy-name canary-minimal
aws $P iam delete-role --role-name vibe-coding-reliability-canary-role
aws $P ec2 describe-iam-instance-profile-associations --filters Name=instance-id,Values=YOUR_EC2_INSTANCE_ID   # then disassociate-iam-instance-profile --association-id ...
aws $P iam remove-role-from-instance-profile --instance-profile-name vibe-coding-reliability-ec2-cwagent --role-name vibe-coding-reliability-ec2-cwagent
aws $P iam delete-instance-profile --instance-profile-name vibe-coding-reliability-ec2-cwagent
aws $P iam detach-role-policy --role-name vibe-coding-reliability-ec2-cwagent --policy-arn arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy
aws $P iam delete-role --role-name vibe-coding-reliability-ec2-cwagent
aws $P ec2 unmonitor-instances --instance-ids YOUR_EC2_INSTANCE_ID
aws $P ec2 terminate-instances --instance-ids YOUR_EC2_INSTANCE_ID   # irreversible; also deletes the root volume
```
