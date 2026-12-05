#!/usr/bin/env bash
# Create the CloudWatch monitoring used in the study (run on YOUR WORKSTATION from the
# repository root). Reconstructed from the AWS CLI commands executed during the study, in order.
# The study ran these steps one at a time and checked each result before continuing; this file
# collects them for reproduction.
#
# This creates billable AWS resources. See README "AWS costs and cleanup".
#
# Required:
#   AWS_PROFILE_NAME   AWS CLI profile                      YOUR_AWS_PROFILE
#   AWS_ACCOUNT_ID     12-digit account ID                  YOUR_AWS_ACCOUNT_ID
#   EC2_INSTANCE_ID    instance running the application     YOUR_EC2_INSTANCE_ID
#   TARGET_URL         application base URL                 http://YOUR_EC2_PUBLIC_IP
#   SSH_HOST           SSH host alias for the instance      YOUR_SSH_HOST
# Optional:
#   AWS_REGION_NAME    default ap-southeast-1
#   S3_BUCKET_NAME     default vibe-coding-reliability-canary-<account>-apse1 (must be globally unique)
#
# All variables are written as ${NAME} on purpose: in zsh, "$ACC:role" is expanded with the
# ":r" modifier and silently corrupts ARNs.
set -euo pipefail

: "${AWS_PROFILE_NAME:?}" "${AWS_ACCOUNT_ID:?}" "${EC2_INSTANCE_ID:?}" "${TARGET_URL:?}" "${SSH_HOST:?}"
REGION="${AWS_REGION_NAME:-ap-southeast-1}"
BUCKET="${S3_BUCKET_NAME:-vibe-coding-reliability-canary-${AWS_ACCOUNT_ID}-apse1}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"          # monitoring/
TAG="Key=Project,Value=vibe-coding-reliability"
a() { aws --profile "${AWS_PROFILE_NAME}" --region "${REGION}" "$@"; }

echo "== 1. EC2 role for the CloudWatch Agent, attached only if the instance has no profile"
a iam create-role --role-name vibe-coding-reliability-ec2-cwagent \
    --assume-role-policy-document "file://${HERE}/iam/ec2-cwagent-trust-policy.json" --tags "${TAG}"
a iam attach-role-policy --role-name vibe-coding-reliability-ec2-cwagent \
    --policy-arn arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy
a iam create-instance-profile --instance-profile-name vibe-coding-reliability-ec2-cwagent --tags "${TAG}"
a iam add-role-to-instance-profile --instance-profile-name vibe-coding-reliability-ec2-cwagent \
    --role-name vibe-coding-reliability-ec2-cwagent
sleep 10
CUR=$(a ec2 describe-instances --instance-ids "${EC2_INSTANCE_ID}" \
    --query 'Reservations[0].Instances[0].IamInstanceProfile.Arn' --output text)
if [ "${CUR}" != "None" ]; then echo "instance already has an instance profile; stopping" >&2; exit 1; fi
a ec2 associate-iam-instance-profile --instance-id "${EC2_INSTANCE_ID}" \
    --iam-instance-profile Name=vibe-coding-reliability-ec2-cwagent

echo "== 2. EC2 detailed monitoring (1-minute CPUUtilization)"
a ec2 monitor-instances --instance-ids "${EC2_INSTANCE_ID}"

echo "== 3. Apache access log group, 7-day retention"
a logs create-log-group --log-group-name /vibe-coding-reliability/apache-access --tags Project=vibe-coding-reliability
a logs put-retention-policy --log-group-name /vibe-coding-reliability/apache-access --retention-in-days 7

echo "== 4. CloudWatch Agent on the instance: memory every 60 s + Apache access log"
scp "${HERE}/cloudwatch-agent/amazon-cloudwatch-agent.json" "${SSH_HOST}:/tmp/amazon-cloudwatch-agent.json"
ssh "${SSH_HOST}" 'sudo dnf install -y amazon-cloudwatch-agent \
  && sudo mv /tmp/amazon-cloudwatch-agent.json /opt/aws/amazon-cloudwatch-agent/etc/amazon-cloudwatch-agent.json \
  && sudo /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl -a fetch-config -m ec2 -s \
       -c file:/opt/aws/amazon-cloudwatch-agent/etc/amazon-cloudwatch-agent.json \
  && sudo /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl -a status'

echo "== 5. Metric filters for request count and HTTP 5xx count"
# CloudWatch treats the bracketed Apache timestamp as one field, so each line has 5 fields.
a logs put-metric-filter --log-group-name /vibe-coding-reliability/apache-access --filter-name HttpRequestCount \
    --filter-pattern '[ts, method, path, status, duration]' \
    --metric-transformations metricName=HttpRequestCount,metricNamespace=VibeCodingReliability,metricValue=1,unit=Count
a logs put-metric-filter --log-group-name /vibe-coding-reliability/apache-access --filter-name Http5xxCount \
    --filter-pattern '[ts, method, path, status=5*, duration]' \
    --metric-transformations metricName=Http5xxCount,metricNamespace=VibeCodingReliability,metricValue=1,defaultValue=0,unit=Count

echo "== 6. Private S3 bucket for canary artifacts, encrypted, objects expire after 7 days"
a s3api create-bucket --bucket "${BUCKET}" --create-bucket-configuration "LocationConstraint=${REGION}"
a s3api put-public-access-block --bucket "${BUCKET}" \
    --public-access-block-configuration "file://${HERE}/s3/public-access-block.json"
a s3api put-bucket-encryption --bucket "${BUCKET}" \
    --server-side-encryption-configuration "file://${HERE}/s3/encryption.json"
a s3api put-bucket-lifecycle-configuration --bucket "${BUCKET}" \
    --lifecycle-configuration "file://${HERE}/s3/lifecycle.json"
a s3api put-bucket-tagging --bucket "${BUCKET}" --tagging 'TagSet=[{Key=Project,Value=vibe-coding-reliability}]'

echo "== 7. Canary execution role with a scoped inline policy"
POLICY=$(mktemp)
sed -e "s/YOUR_S3_BUCKET_NAME/${BUCKET}/g" -e "s/YOUR_AWS_ACCOUNT_ID/${AWS_ACCOUNT_ID}/g" \
    "${HERE}/iam/canary-execution-policy.json" > "${POLICY}"
a iam create-role --role-name vibe-coding-reliability-canary-role \
    --assume-role-policy-document "file://${HERE}/iam/canary-trust-policy.json" --tags "${TAG}"
a iam put-role-policy --role-name vibe-coding-reliability-canary-role --policy-name canary-minimal \
    --policy-document "file://${POLICY}"
rm -f "${POLICY}"
sleep 15

echo "== 8. Canary: upload the script zip to S3 (inline ZipFile upload failed with AWS CLI 2.8.0)"
ZIP=$(mktemp -d)/mcq-canary.zip
(cd "${HERE}/canary" && zip -qr "${ZIP}" nodejs)
a s3 cp "${ZIP}" "s3://${BUCKET}/source/mcq-canary.zip" --only-show-errors
a synthetics create-canary \
    --name mcq-exam-workflow \
    --artifact-s3-location "s3://${BUCKET}/canary/" \
    --execution-role-arn "arn:aws:iam::${AWS_ACCOUNT_ID}:role/vibe-coding-reliability-canary-role" \
    --runtime-version syn-nodejs-5.5 \
    --schedule 'Expression=rate(1 minute),DurationInSeconds=0' \
    --run-config "TimeoutInSeconds=60,EnvironmentVariables={TARGET_URL=${TARGET_URL}}" \
    --success-retention-period-in-days 7 --failure-retention-period-in-days 7 \
    --code "Handler=canary.handler,S3Bucket=${BUCKET},S3Key=source/mcq-canary.zip" \
    --tags Project=vibe-coding-reliability
for _ in $(seq 1 25); do
    S=$(a synthetics get-canary --name mcq-exam-workflow --query 'Canary.Status.State' --output text)
    [ "${S}" = "READY" ] && break
    [ "${S}" = "ERROR" ] && { a synthetics get-canary --name mcq-exam-workflow --query 'Canary.Status.StateReason' --output text; exit 1; }
    sleep 6
done
a synthetics start-canary --name mcq-exam-workflow

echo "== 9. 7-day retention on the canary's Lambda log group (created by Synthetics on first run)"
sleep 90
LG=$(a logs describe-log-groups --log-group-name-prefix /aws/lambda/cwsyn-mcq-exam-workflow \
    --query 'logGroups[0].logGroupName' --output text)
a logs put-retention-policy --log-group-name "${LG}" --retention-in-days 7

echo "== 10. Dashboard with the five research metrics"
BODY=$(mktemp)
sed -e "s/YOUR_EC2_INSTANCE_ID/${EC2_INSTANCE_ID}/g" "${HERE}/cloudwatch-dashboard/dashboard.json" > "${BODY}"
a cloudwatch put-dashboard --dashboard-name vibe-coding-reliability --dashboard-body "file://${BODY}"
rm -f "${BODY}"

echo "done"
