#!/usr/bin/env bash
# Check server recovery and load generator readiness before a trial.
# Usage: readiness_check.sh <label>
# Appends one line to ${RESULTS_DIR:-../results/formal}/readiness-log.csv and exits
# non-zero if any check fails.
#
# Checks:
#   server   1-min load average <= 0.5 and CPU idle >= 90% (5 s vmstat sample)
#   app      GET /exam returns 200 from the load generator
#   canary   state RUNNING and latest run PASSED
#   loadgen  no k6 process running, CPU idle >= 20% (2 s top sample)
set -uo pipefail

LABEL="${1:-check}"
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${RESULTS_DIR:-$HERE/../results/formal}"
mkdir -p "$OUT"
LOG="$OUT/readiness-log.csv"
[ -f "$LOG" ] || echo "utc,label,server_load1,server_cpu_idle,server_mem_avail_mb,app_status,app_time_s,canary_state,canary_last_run,local_cpu_idle,local_free_mb,local_swap_mb,k6_running,result" > "$LOG"

# Environment-specific values (see README "Required configuration values")
TARGET_URL="${TARGET_URL:-http://YOUR_EC2_PUBLIC_IP}"
SSH_HOST="${SSH_HOST:-YOUR_SSH_HOST}"
AWS_PROFILE_NAME="${AWS_PROFILE_NAME:-YOUR_AWS_PROFILE}"
AWS_REGION_NAME="${AWS_REGION_NAME:-ap-southeast-1}"
CANARY_NAME="${CANARY_NAME:-mcq-exam-workflow}"

A="aws --profile $AWS_PROFILE_NAME --region $AWS_REGION_NAME"

read -r LOAD1 IDLE AVAIL < <(ssh "$SSH_HOST" \
  'l=$(cut -d" " -f1 /proc/loadavg); i=$(vmstat 5 2 | tail -1 | awk "{print \$15}"); m=$(free -m | awk "/Mem:/ {print \$7}"); echo "$l $i $m"' 2>/dev/null)
read -r APP_STATUS APP_TIME < <(curl -s -o /dev/null -m 15 -w "%{http_code} %{time_total}" "$TARGET_URL/exam")
CANARY_STATE=$($A synthetics get-canary --name "$CANARY_NAME" --query 'Canary.Status.State' --output text 2>/dev/null)
CANARY_LAST=$($A synthetics get-canary-runs --name "$CANARY_NAME" --max-results 1 --query 'CanaryRuns[0].Status.State' --output text 2>/dev/null)
LOCAL_IDLE=$(top -l 2 -s 1 -n 0 | grep "CPU usage" | tail -1 | sed -E 's/.* ([0-9.]+)% idle.*/\1/')
PAGE=$(sysctl -n hw.pagesize)
LOCAL_FREE=$(( $(vm_stat | awk '/Pages free/ {gsub("\\.","",$3); print $3}') * PAGE / 1048576 ))
LOCAL_SWAP=$(sysctl -n vm.swapusage | sed -E 's/.*used = ([0-9.]+)M.*/\1/')
K6_RUNNING=$(pgrep -x k6 >/dev/null && echo yes || echo no)

FAIL=()
awk "BEGIN{exit !(${LOAD1:-99} <= 0.5)}" || FAIL+=("server load ${LOAD1:-n/a}")
awk "BEGIN{exit !(${IDLE:-0} >= 90)}" || FAIL+=("server idle ${IDLE:-n/a}%")
[ "$APP_STATUS" = "200" ] || FAIL+=("app status $APP_STATUS")
[ "$CANARY_STATE" = "RUNNING" ] || FAIL+=("canary $CANARY_STATE")
[ "$CANARY_LAST" = "PASSED" ] || FAIL+=("canary last run $CANARY_LAST")
[ "$K6_RUNNING" = "no" ] || FAIL+=("k6 already running")
awk "BEGIN{exit !(${LOCAL_IDLE:-0} >= 20)}" || FAIL+=("local idle ${LOCAL_IDLE}%")

RESULT=$([ ${#FAIL[@]} -eq 0 ] && echo READY || echo "NOT_READY: ${FAIL[*]}")
echo "$(date -u +%Y-%m-%dT%H:%M:%SZ),$LABEL,$LOAD1,$IDLE,$AVAIL,$APP_STATUS,$APP_TIME,$CANARY_STATE,$CANARY_LAST,$LOCAL_IDLE,$LOCAL_FREE,$LOCAL_SWAP,$K6_RUNNING,$RESULT" >> "$LOG"
echo "$LABEL: server load=$LOAD1 idle=${IDLE}% | app=$APP_STATUS ${APP_TIME}s | canary=$CANARY_STATE/$CANARY_LAST | local idle=${LOCAL_IDLE}% free=${LOCAL_FREE}MB swap=${LOCAL_SWAP}MB | $RESULT"
[ ${#FAIL[@]} -eq 0 ]
