# Experimental evidence and sanitization record

All evidence is in `load-tests/results/`. `docs/evidence-manifest.csv` lists every published evidence file with its transformation and SHA-256 hashes.

## Evidence inventory

| Folder | Content | Files |
|---|---|---|
| `results/` | Smoke test, 1 VU, 30 s (`smoke-1vu-summary.json`, `smoke-1vu-metrics.csv.gz`) | 2 |
| `results/verification/` | 1 VU, 40 s run that verified the formal trial tooling (export-only HTML report, CloudWatch alignment) | 8 |
| `results/preliminary/` | Preliminary levels 10, 25 and 50 VU, 3 min each, plus `preliminary-summary.csv` | 25 |
| `results/formal/` | 9 formal trials × 8 files, `readiness-log.csv`, `formal-summary.csv`, `formal-aggregate.csv`, `formal-minutes.csv`, `formal-analysis.md` | 77 |

Per formal trial (`<condition>-t<trial>-<vus>vu-<UTC start stamp>`):

| File | Content |
|---|---|
| `-summary.json` | k6 end-of-test summary |
| `-metrics.csv.gz` | k6 timestamped samples, gzip-compressed |
| `-dashboard.html` | Standalone k6 HTML report. Opens offline; no external resources |
| `-console.txt` | k6 console output |
| `-meta.json` | Condition, trial, VUs, think time, duration, k6 process times, workload window from the first and last request |
| `-loadgen.csv` | Load generator CPU idle, k6 CPU and RSS, free RAM, swap |
| `-cloudwatch.json` / `-cloudwatch.csv` | Per-minute CPU, memory, requests, 5xx, 5xx rate, canary duration and success for the workload window; 5-minute CPU credit balance, surplus balance and surplus charged; datapoint completeness |

Formal trials, all on 2026-12-04 (UTC):

| Round | Normal (10 VU) | Increased (25 VU) | Excessive (50 VU) |
|---|---|---|---|
| 1 | `normal-t1-10vu-20261204T161236Z` 16:12:45–16:22:46 | `increased-t1-25vu-20261204T163513Z` 16:35:15–16:45:16 | `excessive-t1-50vu-20261204T165516Z` 16:55:26–17:05:28 |
| 2 | `normal-t2-10vu-20261204T171331Z` 17:13:33–17:23:34 | `increased-t2-25vu-20261204T173442Z` 17:34:45–17:44:46 | `excessive-t2-50vu-20261204T175745Z` 17:57:55–18:07:57 |
| 3 | `normal-t3-10vu-20261204T181551Z` 18:15:54–18:25:55 | `increased-t3-25vu-20261204T183416Z` 18:34:19–18:44:20 | `excessive-t3-50vu-20261204T185145Z` 18:51:47–19:01:51 |

## Transformations applied to published evidence

The original evidence is kept unchanged by the author. Published copies were produced by a local script that only reads the originals.

| Files | Transformation | Measurements affected |
|---|---|---|
| `*-metrics.csv` (14) | gzip level 9, no file name or timestamp in the gzip header. Content unchanged: decompressed bytes equal the original (SHA-256 in the manifest) | None |
| `*-dashboard.html` (13) | In the embedded k6 report payload, the `scriptPath` parameter contained the author's absolute local path. That prefix was replaced with `<PROJECT_ROOT>` and the payload re-encoded (gzip + base64). Every other payload line was verified identical to the original | None |
| `*-console.txt` (13) | Absolute local paths replaced with `<PROJECT_ROOT>`. In one file (`excessive-t3`), the server's public IP in a request error message replaced with `YOUR_EC2_PUBLIC_IP` | None |
| `*-meta.json` (10) | `target_url` public IP replaced with `YOUR_EC2_PUBLIC_IP` | None |
| All other evidence (62) | Unchanged (SHA-256 of original equals published) | None |

No rows, samples, trials or datapoints were removed, added or edited. The manifest marks each file `content_identical_to_original` yes or no. Original hashes are listed only for unchanged files.

### Consistency check

Before publication, `tools/summarize.py` and `tools/analyze_formal.py` were run on decompressed copies of the published evidence. The outputs were byte-identical to the original results: `formal-summary.csv`, `formal-aggregate.csv`, `formal-minutes.csv`, `preliminary-summary.csv` and sections 1–4 of `formal-analysis.md`. Section 5 of `formal-analysis.md` (anomalies and limitations) was written by hand from the same data.

To verify a compressed CSV yourself:

```bash
gunzip -c load-tests/results/formal/normal-t1-10vu-20261204T161236Z-metrics.csv.gz | shasum -a 256
# compare with sha256_original in docs/evidence-manifest.csv
```

## Values replaced in published code and configuration

| Placeholder | Meaning |
|---|---|
| `YOUR_AWS_ACCOUNT_ID` | 12-digit AWS account ID (IAM policy ARNs) |
| `YOUR_EC2_INSTANCE_ID` | EC2 instance ID (dashboard, CloudWatch collection) |
| `YOUR_EC2_PUBLIC_IP` | Public IPv4 of the instance (target URL) |
| `YOUR_S3_BUCKET_NAME` | Canary artifact bucket (the study's name included the account ID) |
| `YOUR_AWS_PROFILE` | AWS CLI profile name |
| `YOUR_SSH_HOST` | SSH host alias for the instance |
| `YOUR_DATABASE_PASSWORD`, `YOUR_DATABASE_USER` | Database credentials |
| `YOUR_APPLICATION_KEY` | Laravel `APP_KEY` |
| `<PROJECT_ROOT>` | Absolute path of the repository on the load generator |

Scripts that held these values now read them from environment variables (`TARGET_URL`, `AWS_PROFILE_NAME`, `AWS_REGION_NAME`, `EC2_INSTANCE_ID`, `SSH_HOST`, `CANARY_NAME`). Because the target URL no longer has a real default, `run_trial.sh` and `preliminary/run-level.sh` pass `TARGET_URL` to k6 explicitly. The study's runs used the same URL through the script default.

## Not published

| Item | Reason | Substitute |
|---|---|---|
| `mcq-exam-app/.env` (local) and the server `.env` | Contain `APP_KEY` and database credentials | `mcq-exam-app/.env.example`, `deploy/config/env.production.example` |
| `mcq-exam-app/vendor/` | Third-party dependencies, 74 MB | `composer.json` + `composer.lock` (identical to the lock file deployed on the server) |
| `storage/framework/sessions/*`, `storage/framework/views/*.php`, `bootstrap/cache/*.php`, `.phpunit.result.cache` | Runtime files. Session files are live session identifiers; compiled views embed local paths | Regenerated at runtime |
| `.kiro/specs/*/tasks.meta.json`, `.kiro/specs/*/.config.kiro` | IDE-internal execution and chat session identifiers, no research content | Spec documents `requirements.md`, `design.md`, `tasks.md` and `.kiro/steering/project.md` are published |
| Canary run artifacts and screenshots in S3, CloudWatch Logs events | Remain in AWS (7-day retention); contain account-specific resource names | Canary outcomes are in each trial's `-cloudwatch.json/.csv` |
| SSH keys, AWS credentials, local SSH and AWS CLI configuration | Personal secrets | Placeholders documented above |
| `.DS_Store` | macOS metadata | — |
