#!/usr/bin/env bash
# Step 1 (run ON the EC2 instance as ec2-user): install Apache, PHP-FPM 8.2, PostgreSQL 16 and Composer.
# Reconstructed from the commands executed during the study, in the same order.
# Target: Amazon Linux 2023 (x86_64).
set -euo pipefail

sudo dnf update -y
sudo dnf install -y httpd git unzip rsync

# On AL2023, curl, tokenizer, fileinfo and ctype are bundled in php8.2-common.
sudo dnf install -y php8.2 php8.2-cli php8.2-common php8.2-fpm php8.2-pgsql php8.2-pdo \
    php8.2-mbstring php8.2-xml php8.2-zip php8.2-opcache php8.2-process

sudo dnf install -y postgresql16 postgresql16-server
sudo postgresql-setup --initdb
sudo systemctl enable --now postgresql

# Composer, installed only if the installer checksum matches the published signature
cd /tmp
EXPECTED=$(curl -sS https://composer.github.io/installer.sig)
php -r "copy('https://getcomposer.org/installer', 'composer-setup.php');"
ACTUAL=$(php -r "echo hash_file('sha384', 'composer-setup.php');")
if [ "$EXPECTED" != "$ACTUAL" ]; then
    echo "Composer installer checksum mismatch" >&2
    rm -f composer-setup.php
    exit 1
fi
sudo php composer-setup.php --install-dir=/usr/local/bin --filename=composer --quiet
rm -f composer-setup.php

php -v | head -1
composer --version
psql --version
