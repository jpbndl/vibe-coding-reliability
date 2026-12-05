#!/usr/bin/env bash
# Step 3 (run on YOUR WORKSTATION from the repository root): copy the application to the
# server, install production dependencies, create .env, migrate and seed.
#
# Required:
#   SSH_HOST       SSH host alias for the EC2 instance (user ec2-user)   e.g. YOUR_SSH_HOST
#   PUBLIC_URL     public base URL of the instance                       e.g. http://YOUR_EC2_PUBLIC_IP
set -euo pipefail

SSH_HOST="${SSH_HOST:?set SSH_HOST (YOUR_SSH_HOST)}"
PUBLIC_URL="${PUBLIC_URL:?set PUBLIC_URL (http://YOUR_EC2_PUBLIC_IP)}"

ssh "$SSH_HOST" 'sudo mkdir -p /var/www/mcq-exam-app && sudo chown ec2-user:ec2-user /var/www/mcq-exam-app'

# Local .env, vendor, logs, sessions and caches are never copied.
rsync -az --delete \
    --exclude '.env' --exclude '.git' --exclude 'vendor' --exclude 'node_modules' \
    --exclude 'storage/logs/*' --exclude 'storage/framework/sessions/*' \
    --exclude 'storage/framework/cache/data/*' --exclude 'storage/framework/views/*' \
    --exclude 'bootstrap/cache/*.php' --exclude '.phpunit.result.cache' \
    -e ssh mcq-exam-app/ "$SSH_HOST:/var/www/mcq-exam-app/"

ssh "$SSH_HOST" 'cd /var/www/mcq-exam-app \
  && mkdir -p storage/logs storage/framework/sessions storage/framework/views storage/framework/cache/data bootstrap/cache \
  && composer install --no-dev --optimize-autoloader --no-interaction'

# Production .env is written on the server; the DB password is read from the root-only file.
ssh "$SSH_HOST" "PUBLIC_URL='$PUBLIC_URL' bash -s" <<'REMOTE'
set -euo pipefail
cd /var/www/mcq-exam-app
PW=$(sudo cat /root/mcq_db_password)
umask 077
cat > .env <<EOF
APP_NAME="MCQ Exam App"
APP_ENV=production
APP_KEY=
APP_DEBUG=false
APP_URL=$PUBLIC_URL

LOG_CHANNEL=single
LOG_LEVEL=error

DB_CONNECTION=pgsql
DB_HOST=127.0.0.1
DB_PORT=5432
DB_DATABASE=mcq_exam
DB_USERNAME=mcq_app
DB_PASSWORD=$PW

BROADCAST_DRIVER=log
CACHE_DRIVER=file
FILESYSTEM_DISK=local
QUEUE_CONNECTION=sync
SESSION_DRIVER=file
SESSION_LIFETIME=120
EOF
php artisan key:generate --force
php artisan migrate --force
php artisan db:seed --force
REMOTE
