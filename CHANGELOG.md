# Unreleased

# 2.8.0

* Base image is now Debian 13 (trixie) instead of Ubuntu 24.04: Debian provides free security updates for the full package set
* The default SSH user is now `admin` (was `ubuntu`)
* The AMI no longer includes the ImageMagick command-line tools: Mastodon 4.6 removed ImageMagick support and processes images with libvips
* Upgrade Mastodon from 4.6.6 to 4.6.14
  * Security: 4.6.7 fixes a 2FA bypass for LDAP/PAM/SSO accounts and disabled staff keeping admin API access. 4.6.10 hardens ActivityPub identifier verification. 4.6.11 fixes a JSON-LD denial of service. 4.6.13 fixes an LD-Signature verification bypass. 4.6.14 fixes a low-severity open redirect.
  * Ruby 4.0.5 -> 4.0.10 (upstream default since 4.6.10/4.6.12); Node 24 unchanged; assets recompiled in the AMI. Database migrations run automatically at boot as before.
* Upgrade oe-patterns-cdk-common 4.5.2 -> 4.8.0: Aurora PostgreSQL 15.13 -> 15.19 (15.13 reaches end of standard support 2026-12-31). The stack update upgrades the cluster in place; the database is offline for a few minutes, so run it in a maintenance window.
* Fix a first-boot race where Mastodon's Redis host could be empty: CloudFormation can create the launch template before the ElastiCache cluster has an endpoint. Each instance now looks the Redis endpoint up at boot (waits up to 5 minutes). The ASG creation timeout goes from 15 to 20 minutes to cover the wait.
* Fix the streaming server log: since Mastodon 4.3 the streaming server runs as `mastodon-streaming@4000`, whose output went to syslog instead of `/var/log/mastodon-streaming.log` and its CloudWatch stream. It now goes there again.
* devenv 2.8.3 -> 2.8.7
* Bump versioned AMI parameter to `AsgAmiIdv280`

# 2.7.0

* Upgrade Mastodon to 4.6.6 (bug fixes: emoji search cancellation, oversized profile image crop uploads, media attachment limit enforcement, collection handling, domain block impact queries, webfinger error handling; no dependency/runtime changes)

# 2.6.0

* Upgrade Mastodon to 4.6.4 (security fixes: incorrect permission enforcement, SSRF protection bypass via IPv4-compatible IPv6 addresses; low-risk patch release, no dependency/runtime changes)

# 2.5.0

* Upgrade Mastodon to 4.6.3
* Upgrade Ruby to 4.0.5
* Upgrade devenv image to 2.8.3
* Fix packer script build failure caused by `set -eux` + `crontab -l` on fresh installs
* Fix integration test setup (missing test dependencies in devenv image, missing env var passthrough in docker-compose)

# 2.4.0

* Fix TaskCat tests
* Upgrade CDK, Packer, TaskCat
* Upgrade Mastodon to 4.5.9

# 2.3.0

* Upgrade Mastodon to 4.5.1
* Upgrade Node.js to 24 LTS
* Upgrade Ruby to 3.4.7
* Upgrade OE Common Constructs to 4.3.0
  * Upgrade Aurora PostgreSQL to 15.13 (was 15.4)
  * Upgrade ElastiCache Redis to 7.0 (was 6.2)

# 2.2.0

* Upgrade Mastodon to 4.4.1
* Adding TaskCat tests
* Increasing root volume size to 40GB
* Upgrade OE Common Constructs to 4.2.6

# 2.1.0

* Upgrade Mastodon to 4.3.1
* Upgrade Ruby to 3.3.5
* Upgrade Ubuntu to 24.04
* Upgrade OE Common Constructs to 4.1.0
* Update REDIS maxmemory-policy to 'noeviction'
* Add hourly cronjob for tootctl search deploy

# 2.0.0

* Upgrade Mastodon to 4.2.8
* Upgrade Node.js to 20
* Upgrade OE Common Constructs to 3.20.0
  * Upgrade Postgresql Aurora Clusters to 15.4 *causes downtime during upgrade*
* Upgrade OE devenv to 2.5.1
  * Upgrade CDK to 2.120.0
  * Update pricing

# 1.3.0

* Updated AWS Calculator link to use smaller default instance types
* Upgrade to Mastodon 4.2.5
* Upgrade to Ruby 3.2.3
* Add weekly cron jobs as described here: https://docs.joinmastodon.org/admin/setup/#cleanup
* python linting cleanup

# 1.2.0

* Upgrade to Mastodon 4.1.2
* Move to shared packer templates
* Add FirstUseInstructions Output
* Upgrade to Ubuntu 22.04
* Assets bucket permission updates

# 1.1.0

* [Fixing apex DNS issue](https://github.com/ordinaryexperts/aws-marketplace-oe-patterns-cdk-common/issues/5)
* Upgrade to Mastodon 4.1.0
* Smaller defaults
* Move from launch configs to launch templates

# 1.0.0

* Initial development
* Upgrade to Mastodon 4.0.2
