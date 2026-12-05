# Service reliability monitoring (Amazon CloudWatch)

All monitoring runs in `ap-southeast-1`. Resource names are the ones used in the study. Values in `YOUR_*` form must be supplied (see the root README).

## Research metrics

| # | Metric | Source | Namespace / metric | Interval | Statistic |
|---|---|---|---|---|---|
| 1 | CPU utilization | EC2, detailed monitoring | `AWS/EC2` `CPUUtilization` (dimension `InstanceId`) | 60 s | Average |
| 2 | Memory utilization | CloudWatch Agent | `CWAgent` `mem_used_percent` (dimension `InstanceId`) | 60 s | Average |
| 3 | Application error rate | Apache access log → metric filters | `VibeCodingReliability` `Http5xxCount`, `HttpRequestCount` | 60 s | Sum, then expression |
| 4 | Synthetic transaction response time | CloudWatch Synthetics | `CloudWatchSynthetics` `Duration` (dimension `CanaryName`) | 1 run / min | Average |
| 5 | Synthetic transaction success rate | CloudWatch Synthetics | `CloudWatchSynthetics` `SuccessPercent` (dimension `CanaryName`) | 1 run / min | Average |

Also observed (instance is burstable, unlimited credit mode): `AWS/EC2` `CPUCreditBalance`, `CPUSurplusCreditBalance`, `CPUSurplusCreditsCharged` (5-minute values).

### HTTP 5xx error rate

Apache writes one line per request in the format `LogFormat "%t %m %U %>s %D"`, for example:

```
[04/Dec/2026:09:22:36 +0000] GET /exam 200 239306
```

CloudWatch Logs treats the bracketed timestamp as one field, so each line has 5 space-delimited fields:

| Filter | Pattern | Metric value | Default value |
|---|---|---|---|
| `HttpRequestCount` | `[ts, method, path, status, duration]` | 1 | none |
| `Http5xxCount` | `[ts, method, path, status=5*, duration]` | 1 | 0 |

Error rate per minute, as used on the dashboard:

```
IF(FILL(req, 0) > 0, 100 * FILL(err, 0) / FILL(req, 0), 0)
```

The dashboard shows 0% for a minute with no requests. The analysis tooling (`load-tests/tools/collect_cloudwatch.py`) does not fill: a minute with no request datapoint has an empty error rate, so missing data is never counted as a successful observation. Status 419 (CSRF) and other 4xx codes are not counted as errors.

## Files

| Path | Content |
|---|---|
| `canary/nodejs/node_modules/canary.js` | Synthetics canary script (runtime `syn-nodejs-5.5`, no browser). The folder layout is required by the Synthetics Node.js runtime |
| `cloudwatch-agent/amazon-cloudwatch-agent.json` | Agent config: `mem_used_percent` every 60 s, ships `/var/log/httpd/mcq_access.log` |
| `cloudwatch-logs/metric-filters.json` | The two metric filters above |
| `cloudwatch-logs/log-groups.json` | Log group and 7-day retention |
| `cloudwatch-dashboard/dashboard.json` | Dashboard `vibe-coding-reliability` with the five metrics |
| `synthetics/canary-config.json` | Canary settings as exported. The `TARGET_URL` environment variable is not returned by the API; it was set at creation (see `scripts/setup-monitoring.sh`) |
| `iam/` | Trust and permission policies (generic identifiers) |
| `s3/` | Canary artifact bucket settings: public access blocked, SSE-S3 (AES256), objects expire after 7 days |
| `scripts/setup-monitoring.sh` | AWS CLI commands that create all of the above, in the order used |

## Synthetic transaction

Each canary run is one full examination:

1. `GET /exam` must return 200 and set a Laravel session cookie. The page must contain a CSRF token and exactly 10 questions with 4 options each.
2. The canary builds the answers from a fixed answer key (zero-based option position per question, mirroring `mcq-exam-app/database/seeders/ExamSeeder.php`).
3. `POST /exam/submit` with the session cookie and CSRF token must return 200.
4. The result must be exactly `10 out of 10`.

Any failed check throws, which records the run as failed (`SuccessPercent` 0). `Duration` covers the whole run. Request timeout is 20 s, canary timeout 60 s, schedule `rate(1 minute)`.

## IAM permissions

| Principal | Trust | Permissions |
|---|---|---|
| `vibe-coding-reliability-ec2-cwagent` (EC2 instance profile) | `ec2.amazonaws.com` | AWS managed `CloudWatchAgentServerPolicy` |
| `vibe-coding-reliability-canary-role` | `lambda.amazonaws.com` | Inline `canary-minimal`: `s3:PutObject` on `arn:aws:s3:::YOUR_S3_BUCKET_NAME/*`, `s3:GetBucketLocation` on the bucket, `logs:CreateLogGroup/CreateLogStream/PutLogEvents` on `arn:aws:logs:ap-southeast-1:YOUR_AWS_ACCOUNT_ID:log-group:/aws/lambda/cwsyn-*`, `cloudwatch:PutMetricData` limited to namespace `CloudWatchSynthetics` |

The operator who runs `setup-monitoring.sh` needs permission to create IAM roles and instance profiles, pass the canary role (`iam:PassRole`), associate an instance profile, enable instance monitoring, create log groups and metric filters, create an S3 bucket, create and start a canary, and put a dashboard.

## Retention

- Log group `/vibe-coding-reliability/apache-access`: 7 days
- Canary Lambda log group `/aws/lambda/cwsyn-mcq-exam-workflow-*`: 7 days
- Canary run artifacts in S3: 7 days (success and failure retention, plus bucket lifecycle)
- CloudWatch metrics: AWS default (1-minute datapoints for 15 days, then 5-minute for 63 days)
