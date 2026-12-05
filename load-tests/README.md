# k6 workload tests: MCQ exam application

`exam-workload.js` runs the full examination workflow against the deployed application:

1. `GET /exam` (checks status 200, session cookie, CSRF token, 10 questions with 4 options each)
2. Think time (simulated answering)
3. `POST /exam/submit` with the session cookie, CSRF token and predefined correct answers
4. Checks that the score is exactly `10 out of 10`

Each iteration clears the virtual user's cookies, so every iteration is a new examinee with its own session.

Requires k6 v2.x (tested with v2.4.0), Python 3, the AWS CLI, and SSH access to the server. Run commands from this folder.

## Required configuration

Set these before running any command below. The tooling reads them from the environment.

```bash
export TARGET_URL=http://YOUR_EC2_PUBLIC_IP   # base URL of the deployed application
export AWS_PROFILE_NAME=YOUR_AWS_PROFILE      # AWS CLI profile with CloudWatch/Synthetics read access
export AWS_REGION_NAME=ap-southeast-1          # region used in the study
export EC2_INSTANCE_ID=YOUR_EC2_INSTANCE_ID   # instance whose CPU, memory and credits are collected
export SSH_HOST=YOUR_SSH_HOST                  # SSH host alias for the server (readiness check)
export CANARY_NAME=mcq-exam-workflow           # canary name used in the study
```

## Parameters

| Variable | Default | Meaning |
|---|---|---|
| `TARGET_URL` | `http://YOUR_EC2_PUBLIC_IP` (placeholder, must be set) | Base URL of the application |
| `VUS` | `1` | Number of virtual users (constant) |
| `DURATION` | `1m` | Test length, k6 format (`30s`, `5m`, `1h`) |
| `THINK_TIME` | `1` | Seconds between GET and POST; `0` disables |
| `TEST_ID` | `adhoc` | Label added to every sample; use one per run |

## Metrics

| Research metric | k6 metric |
|---|---|
| Transaction duration | `transaction_duration` (GET + POST time, think time excluded) |
| Transaction success rate | `transaction_success` (all checks passed, including exact score) |
| HTTP response time | `http_req_duration` (per request; CSV `name` column splits GET and POST) |
| Error rate | `http_req_failed` (any status ≥ 400 or network error), `http_5xx_rate` (5xx only, comparable to the CloudWatch error rate) |
| Throughput | `http_reqs` (requests/s), `transactions_completed` (successful transactions/s) |
| Completed iterations | `iterations`, `transactions_completed`; `transactions_failed` appears only when a transaction fails |

## Commands

Smoke test (1 virtual user):

```bash
mkdir -p results
k6 run -e TARGET_URL=$TARGET_URL -e VUS=1 -e DURATION=30s -e TEST_ID=smoke-1vu \
  --summary-export=results/smoke-1vu-summary.json \
  --out csv=results/smoke-1vu-metrics.csv \
  exam-workload.js
```

Parameterized run with exported results (example: 20 users for 10 minutes):

```bash
TEST_ID=run-20vu-10m
k6 run -e TARGET_URL=$TARGET_URL -e VUS=20 -e DURATION=10m -e THINK_TIME=1 -e TEST_ID=$TEST_ID \
  --summary-mode=full \
  --summary-export=results/$TEST_ID-summary.json \
  --out csv=results/$TEST_ID-metrics.csv \
  exam-workload.js | tee results/$TEST_ID-console.txt
```

Different target (for example a local copy of the app):

```bash
k6 run -e TARGET_URL=http://127.0.0.1:8001 -e VUS=1 -e DURATION=30s exam-workload.js
```

## Output files

- `*-summary.json`: end-of-test aggregates for every metric
- `*-metrics.csv`: one row per sample with timestamp, `name` (endpoint), `status` and `test_id`
- `*-console.txt`: the printed summary, if you use `tee`

To match a run against CloudWatch, use the first and last timestamps in the CSV. They are Unix epoch seconds, UTC.

## Formal trials

Run each trial as a background process, one at a time:

```bash
./tools/run_trial.sh <condition> <trial> <vus> [duration] [think_time]
# example
./tools/run_trial.sh normal 1 10 10m 1
```

The runner:
- creates a unique test ID `<condition>-t<trial>-<vus>vu-<UTC timestamp>` and refuses to overwrite existing files
- exports the HTML report with the live dashboard disabled (`K6_WEB_DASHBOARD_PORT=-1`), so no browser can keep k6 running
- samples the local load generator during the run (CPU idle, k6 CPU and memory, free RAM, swap)
- records the workload window from the first and last request in the k6 CSV
- waits 5 minutes (`SETTLE_SECONDS`) for recovery and delayed datapoints, then collects CloudWatch metrics for that window

Evidence per trial in `results/formal/<TEST_ID>-*`:

| File | Content |
|---|---|
| `summary.json` | k6 end-of-test summary |
| `metrics.csv` | k6 timestamped samples |
| `dashboard.html` | standalone k6 HTML report |
| `console.txt` | k6 console output |
| `meta.json` | condition, trial, VUs, think time, duration, k6 process times, workload window |
| `loadgen.csv` | local load generator statistics |
| `cloudwatch.json` / `.csv` | per-minute CPU, memory, requests, 5xx, 5xx rate, canary duration and success, plus 5-minute credit balance and surplus |

CloudWatch rules: a minute is `full_minute=1` only if it is entirely inside the workload window. Missing datapoints stay empty; they are never filled with 0 or 100. The 5xx rate is empty for a minute with no request count.

Before each trial, check server recovery and load generator readiness. It appends to `results/formal/readiness-log.csv` and exits non-zero if not ready:

```bash
./tools/readiness_check.sh pre-R1-normal-t1
```

The study ran three rounds in rotation (normal 10 VU, increased 25 VU, excessive 50 VU), 10 minutes each, 1 s think time, with at least 5 minutes of recovery between trials.

## Analysis

The published raw metrics CSVs are gzip-compressed (`*-metrics.csv.gz`). Decompress them before running the analysis:

```bash
find results -name '*-metrics.csv.gz' -exec gunzip -k {} +
```

Then rebuild the comparison tables:

```bash
python3 tools/summarize.py results/formal results/formal/formal-summary.csv
python3 tools/analyze_formal.py results/formal
python3 tools/summarize.py results/preliminary results/preliminary/preliminary-summary.csv
```

`summarize.py` builds the per-trial table. Statistics use full minutes only, and each row shows how many CloudWatch datapoints were present. `analyze_formal.py` writes `formal-aggregate.csv` (mean and sample SD per condition), `formal-minutes.csv` (per-minute k6 and CloudWatch values) and `formal-analysis.md`.

`collect_cloudwatch.py` and `finalize_meta.py` are called by `run_trial.sh`. They can be re-run on a trial prefix, but CloudWatch keeps 1-minute datapoints for only 15 days.

## Notes

- Close any browser tab showing a live k6 dashboard. With the live dashboard enabled, k6 does not exit while a tab is connected.
- No pass/fail thresholds are set yet. The run exits with code 0 even if transactions fail, so read `transaction_success` and the checks in the summary.
- `ANSWER_KEY` in the script mirrors `mcq-exam-app/database/seeders/ExamSeeder.php`. Update it if the questions change.
- The CloudWatch canary adds about 2 requests per minute to the server during any test.
- The machine running k6 can become the bottleneck at high VU counts. Watch its CPU during large runs.
