#!/usr/bin/env bash
# Run one preliminary workload level and record everything needed for analysis.
# Kept as the record of how the preliminary levels were run (live dashboard on port 5665).
# For formal trials use ../tools/run_trial.sh instead.
# Usage: ./run-level.sh <VUS> [DURATION] [THINK_TIME]
# Outputs in results/preliminary/<TEST_ID>-*:
#   summary.json, metrics.csv, dashboard.html, console.txt, meta.json, loadgen.csv
set -uo pipefail

VUS="${1:?usage: run-level.sh <VUS> [DURATION] [THINK_TIME]}"
DURATION="${2:-3m}"
THINK_TIME="${3:-1}"
TEST_ID="prelim-${VUS}vu"

HERE="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="$HERE/../exam-workload.js"
OUT="$HERE/../results/preliminary"
mkdir -p "$OUT"
P="$OUT/$TEST_ID"

# Local load generator sampler: overall CPU idle % and k6 process CPU % / RSS MB
sample_loadgen() {
    echo "epoch,cpu_idle_pct,k6_cpu_pct,k6_rss_mb" > "$P-loadgen.csv"
    while true; do
        idle=$(top -l 2 -s 1 -n 0 | grep "CPU usage" | tail -1 | sed -E 's/.* ([0-9.]+)% idle.*/\1/')
        pid=$(pgrep -f "k6 run .*TEST_ID=$TEST_ID" | head -1)
        if [ -n "$pid" ]; then
            read -r cpu rss < <(ps -o %cpu=,rss= -p "$pid")
            echo "$(date +%s),$idle,$cpu,$((rss / 1024))" >> "$P-loadgen.csv"
        fi
        sleep 2
    done
}

sample_loadgen &
SAMPLER=$!

START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
K6_WEB_DASHBOARD=true \
K6_WEB_DASHBOARD_EXPORT="$P-dashboard.html" \
k6 run -e TARGET_URL="${TARGET_URL:-http://YOUR_EC2_PUBLIC_IP}" \
    -e VUS="$VUS" -e DURATION="$DURATION" -e THINK_TIME="$THINK_TIME" -e TEST_ID="$TEST_ID" \
    --summary-mode=full \
    --summary-export="$P-summary.json" \
    --out csv="$P-metrics.csv" \
    "$SCRIPT" > "$P-console.txt" 2>&1
RC=$?
END=$(date -u +%Y-%m-%dT%H:%M:%SZ)

kill "$SAMPLER" 2>/dev/null
wait "$SAMPLER" 2>/dev/null

cat > "$P-meta.json" <<EOF
{"test_id":"$TEST_ID","vus":$VUS,"duration":"$DURATION","think_time":$THINK_TIME,"start_utc":"$START","end_utc":"$END","k6_exit_code":$RC}
EOF
echo "$TEST_ID start=$START end=$END exit=$RC"
