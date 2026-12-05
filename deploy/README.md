# Infrastructure and deployment

## Experimental environment

| Item | Value used in the study |
|---|---|
| Cloud / region | AWS, `ap-southeast-1` (Singapore), AZ `ap-southeast-1a` |
| Instance | 1 × EC2 `t3.small` (2 vCPU, 2 GiB), x86_64, CPU credits **unlimited** mode |
| AMI | `al2023-ami-2023.12.20261127.0-kernel-6.18-x86_64` (Amazon Linux 2023, owner `amazon`) |
| Kernel | 6.18.62-127.181.amzn2023.x86_64 |
| Storage | 20 GiB gp3 root volume (3000 IOPS, 125 MB/s), `/dev/xvda` |
| Monitoring | EC2 detailed monitoring enabled (1-minute metrics) |
| Network | Public IPv4, no load balancer, no Elastic IP |
| Security group inbound | TCP 80 and TCP 22, both from `0.0.0.0/0` during the study |
| Topology | Apache, PHP-FPM, Laravel and PostgreSQL on the same instance |

Restrict TCP 22 to your own address range when reproducing. The study left it open to all sources.

## Software versions on the server

| Component | Version |
|---|---|
| Apache HTTP Server | 2.4.71 (Amazon Linux), MPM `event` |
| PHP / PHP-FPM | 8.2.36 (`php8.2-*` packages) |
| PostgreSQL | 16.16 (`postgresql16-server`) |
| Composer | 2.11.3 |
| Laravel Framework | 10.50.5 (from `mcq-exam-app/composer.lock`) |
| Amazon CloudWatch Agent | 1.300073.2 |

## Server configuration

| File | Purpose |
|---|---|
| `config/httpd-mcq-exam.conf` | Virtual host `/etc/httpd/conf.d/mcq-exam.conf`. Defines the `mcq_access` log format `"%t %m %U %>s %D"` used for the error-rate metric and server-side timing |
| `config/php-fpm-www-active.conf` | Active lines of `/etc/php-fpm.d/www.conf`. Package defaults, not changed: `pm = dynamic`, `pm.max_children = 50`, `pm.start_servers = 5`, `pm.min_spare_servers = 5`, `pm.max_spare_servers = 35`, Unix socket `/run/php-fpm/www.sock` |
| `config/pg_hba-active.conf` | Active lines of `pg_hba.conf`. Only the loopback `host all all` lines were changed from `ident` to `scram-sha-256` |
| `config/env.production.example` | Production `.env` keys (`APP_ENV=production`, `APP_DEBUG=false`, `DB_CONNECTION=pgsql`, `SESSION_DRIVER=file`, `LOG_CHANNEL=single`, `LOG_LEVEL=error`) |

PostgreSQL ran with package defaults: `listen_addresses = localhost`, `max_connections = 100`. SELinux was in permissive mode, as shipped on the AMI.

## Deployment procedure

The scripts below are the commands executed during the study, collected per step. They were run one step at a time with a check after each step.

1. **Provision** one `t3.small` instance as specified above with an SSH key pair. Allow inbound TCP 80, and TCP 22 from your own address. Add an SSH host alias (shown here as `YOUR_SSH_HOST`) for user `ec2-user`.
2. **Packages** (on the server): `scripts/01-server-packages.sh` installs Apache, PHP 8.2 with FPM, PostgreSQL 16 and Composer (installer checksum verified).
3. **Database** (on the server): `scripts/02-postgresql.sh` creates role `mcq_app` and database `mcq_exam`. The password is generated on the server into `/root/mcq_db_password` and never printed.
4. **Application** (on your workstation, from the repository root):

   ```bash
   SSH_HOST=YOUR_SSH_HOST PUBLIC_URL=http://YOUR_EC2_PUBLIC_IP ./deploy/scripts/03-deploy-app.sh
   ```

   This copies `mcq-exam-app/` without `.env` or `vendor`, runs `composer install --no-dev --optimize-autoloader`, writes the production `.env`, generates `APP_KEY`, migrates and seeds 10 questions and 40 options.
5. **Web server** (on the server): `scripts/04-apache-php-fpm.sh` sets permissions, writes the virtual host, and enables `php-fpm` and `httpd`.
6. **Verify** from your workstation: `curl -s -o /dev/null -w "%{http_code}\n" http://YOUR_EC2_PUBLIC_IP/exam` returns `200`. A POST without a CSRF token returns `419`.

Then set up monitoring with `monitoring/scripts/setup-monitoring.sh` (see `monitoring/README.md`).
