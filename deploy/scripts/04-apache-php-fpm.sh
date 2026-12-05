#!/usr/bin/env bash
# Step 4 (run ON the EC2 instance as ec2-user): permissions, Apache virtual host, start services.
# PHP-FPM uses the Amazon Linux 2023 default pool (/etc/php-fpm.d/www.conf, pm = dynamic,
# pm.max_children = 50); Apache reaches it through /etc/httpd/conf.d/php.conf (proxy_fcgi).
set -euo pipefail

cd /var/www/mcq-exam-app
# ec2-user owns the code; the apache group may write only storage/ and bootstrap/cache
sudo chgrp -R apache storage bootstrap/cache
sudo chmod -R ug+rwX storage bootstrap/cache
sudo find storage bootstrap/cache -type d -exec chmod g+s {} +
sudo chgrp apache .env && sudo chmod 640 .env

# Virtual host with the research access log format:
#   %t timestamp, %m method, %U path, %>s final status, %D duration in microseconds
sudo tee /etc/httpd/conf.d/mcq-exam.conf >/dev/null <<'EOF'
LogFormat "%t %m %U %>s %D" mcq_access

<VirtualHost *:80>
    ServerName vibe-coding-reliability
    DocumentRoot /var/www/mcq-exam-app/public

    <Directory /var/www/mcq-exam-app/public>
        AllowOverride All
        Require all granted
    </Directory>

    ErrorLog /var/log/httpd/mcq_error.log
    CustomLog /var/log/httpd/mcq_access.log mcq_access
</VirtualHost>
EOF

sudo httpd -t
sudo systemctl enable --now php-fpm httpd
systemctl is-active php-fpm httpd postgresql

# Local check: expect 200
curl -s -o /dev/null -w "GET /exam -> %{http_code}\n" http://127.0.0.1/exam
