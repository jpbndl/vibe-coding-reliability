#!/usr/bin/env bash
# Step 2 (run ON the EC2 instance as ec2-user): create the application database and role.
# The password is generated on the server and written to a root-only file. It is never printed.
set -euo pipefail

sudo bash -c '
umask 077
PW=$(openssl rand -hex 16)
echo "$PW" > /root/mcq_db_password
sudo -u postgres psql -v ON_ERROR_STOP=1 -c "CREATE ROLE mcq_app LOGIN PASSWORD '"'"'$PW'"'"';"
sudo -u postgres psql -v ON_ERROR_STOP=1 -c "CREATE DATABASE mcq_exam OWNER mcq_app;"
'

# Password login over loopback: change the two loopback "host all all" lines from ident
# to scram-sha-256. A backup is kept as pg_hba.conf.bak. PostgreSQL listens on localhost only.
sudo cp /var/lib/pgsql/data/pg_hba.conf /var/lib/pgsql/data/pg_hba.conf.bak
sudo sed -i -E '/^host\s+all\s+all\s+(127\.0\.0\.1\/32|::1\/128)\s+ident/ s/ident/scram-sha-256/' \
    /var/lib/pgsql/data/pg_hba.conf
sudo systemctl reload postgresql

sudo grep -E '^host\s+all' /var/lib/pgsql/data/pg_hba.conf
sudo bash -c 'PGPASSWORD=$(cat /root/mcq_db_password) psql -h 127.0.0.1 -U mcq_app -d mcq_exam -tc "select current_user, current_database();"'
