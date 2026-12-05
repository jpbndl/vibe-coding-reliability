#!/usr/bin/env bash
# Run one workload trial and collect all evidence.
#
# Usage: run_trial.sh <condition> <trial> <vus> [duration] [think_time]
#   condition   label, e.g. normal | increased | excessive
#   trial       trial number, e.g. 1
#   vus         virtual users
#   duration    k6 duration (default 10m)
#   think_time  seconds (default 1)
#
# Environment:
#   RESULTS_DIR    output folder (default ../results/formal)
#   SETTLE_SECONDS wait after load before CloudWatch collection (default 300)
#
# Outputs, all prefixed <RESULTS_DIR>/<TEST_ID>:
#   -summary.json      k6 end-of-test summary
#   -metrics.csv       k6 timestamped samples
#   -dashboard.html    standalone k6 HTML report (live dashboard disabled)
#   -console.txt       k6 console output
#   -loadgen.csv       local load generator CPU, memory, swap and k6 process usage
#   -meta.json         condition, trial, parameters, process and workload timestamps
#   -cloudwatch.json   CloudWatch series aligned to the workload window
#   -cloudwatch.csv    one row per minute of the workload window
#
# Run it as a background process. Do not run trials in parallel.
set -uo pipefail

CONDITION="${1:?usage: run_trial.sh <condition> <trial> <vus> [duration] [think_time]}"
TRIAL="${2:?trial number required}"
VUS="${3:?vus required}"
DURATION="${4:-10m}"
THINK_TIME="${5:-1}"

HERE="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="$HERE/../exam-workload.js"
OUT="${RESULTS_DIR:-$HERE/../results/formal}"
SETTLE_SECONDS="${SETTLE_SECONDS:-300}"
mkdir -p "$OUT"

STAMP=$(date -u +%Y%m%dT%H%M%SZ)
TEST_ID="${CONDITION}-t${TRIAL}-${VUS}vu-${STAMP}"
P="$OUT/$TEST_ID"
if ls "$P"-* >/dev/null 2>&1; then
    echo "refusing to overwrite existing results for $TEST_ID" >&2
    exit 1
fi

# Environment-specific values (see README "Required configuration values")
TARGET_URL="${TARGET_URL:-http://YOUR_EC2_PUBLIC_IP}"
AWS_PROFILE_NAME="${AWS_PROFILE_NAME:-YOUR_AWS_PROFILE}"
AWS_REGION_NAME="${AWS_REGION_NAME:-ap-southeast-1}"
CANARY_NAME="${CANARY_NAME:-mcq-exam-workflow}"

# Pre-run state
CANARY_STATE=$(aws --profile "$AWS_PROFILE_NAME" --region "$AWS_REGION_NAME" synthetics get-canary \
    --name "$CANARY_NAME" --query 'Canary.Status.State' --output text 2>/dev/null || echo unknown)

PROCESS_START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
K6_WEB_DASHBOARD=true \
K6_WEB_DASHBOARD_PORT=-1 \
K6_WEB_DASHBOARD_EXPORT="$P-dashboard.html" \
k6 run -e TARGET_URL="$TARGET_URL" -e VUS="$VUS" -e DURATION="$DURATION" -e THINK_TIME="$THINK_TIME" -e TEST_ID="$TEST_ID" \
    --summary-mode=full \
    --summary-export="$P-summary.json" \
    --out csv="$P-metrics.csv" \
    "$SCRIPT" > "$P-console.txt" 2>&1 &
K6PID=$!

# Local load generator sampler, every ~3 s while k6 runs
echo "epoch,cpu_idle_pct,k6_cpu_pct,k6_rss_mb,mem_free_mb,swap_used_mb" > "$P-loadgen.csv"
PAGE=$(sysctl -n hw.pagesize)
while kill -0 "$K6PID" 2>/dev/null; do
    idle=$(top -l 2 -s 1 -n 0 | grep "CPU usage" | tail -1 | sed -E 's/.* ([0-9.]+)% idle.*/\1/')
    read -r cpu rss < <(ps -o %cpu=,rss= -p "$K6PID" 2>/dev/null || echo "0 0")
    free_pages=$(vm_stat | awk '/Pages free/ {gsub("\\.","",$3); print $3}')
    swap=$(sysctl -n vm.swapusage | sed -E 's/.*used = ([0-9.]+)M.*/\1/')
    echo "$(date +%s),$idle,$cpu,$((rss / 1024)),$((free_pages * PAGE / 1048576)),$swap" >> "$P-loadgen.csv"
    sleep 1
done </dev/null >/dev/null 2>&1
wait "$K6PID"
RC=$?
PROCESS_EXIT=$(date -u +%Y-%m-%dT%H:%M:%SZ)

cat > "$P-meta.json" <<EOF
{"test_id":"$TEST_ID","condition":"$CONDITION","trial":$TRIAL,"vus":$VUS,"duration":"$DURATION","think_time":$THINK_TIME,
 "target_url":"$TARGET_URL","canary_state_before":"$CANARY_STATE",
 "start_utc":"$PROCESS_START","end_utc":"$PROCESS_EXIT","k6_exit_code":$RC}
EOF
python3 "$HERE/finalize_meta.py" "$P"

# Recovery and CloudWatch settling period, then aligned collection
echo "waiting ${SETTLE_SECONDS}s for recovery and CloudWatch datapoints"
sleep "$SETTLE_SECONDS"
python3 "$HERE/collect_cloudwatch.py" "$P"
echo "done: $TEST_ID (k6 exit $RC)"
