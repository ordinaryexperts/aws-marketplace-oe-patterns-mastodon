# Unreleased

* The instance now reports success to CloudFormation only once Mastodon answers `/health` (the load balancer's health check) through nginx, within 10 minutes, rather than when `systemctl restart` returns. Boot also fails when `rake db:migrate` fails, and instead of configuring Mastodon with a secret that is missing, empty or `null` (a failed Secrets Manager or Parameter Store fetch, or a failed `check-secrets.py`). Before, a failed migration still signalled success.

# 3.0.0

**Upgrade notes for existing 2.x stacks. Plan a 1-hour maintenance window.**

* Before you update, take a manual snapshot of the Aurora cluster: RDS console, the stack's `DbCluster`, Actions, Take snapshot. The update runs Mastodon's database migrations, and you can't roll the database back to 4.6 afterwards.
* Update the stack with the 3.0.0 template and keep your existing parameter values. Don't change `RedisClusterCacheNodeType` in the same update. You can change it in a later update.
* What the update does:
  * Mastodon 5.0 needs Redis 7.2 or newer, which ElastiCache offers only as Valkey. So the update upgrades the ElastiCache Redis OSS 7.0 cluster to Valkey 8.2 in place. All Redis data is kept, including Sidekiq queues, scheduled jobs, retries and home feeds, and the endpoint doesn't change. Redis stays readable throughout. Writes pause for a few seconds at the switch-over.
  * A new 3.0.0 instance starts, waits for Valkey, and runs the 4.6 to 5.0 database migrations, which include the long 4.7 migrations. Only then does it replace the 2.8.0 instance. The new instance has 60 minutes to finish booting (was 20). On a server with a large database the migrations can take much longer than in our test, and if they exceed that limit, the update rolls back.
  * Until the switch, the 2.8.0 instance keeps serving on a database that is already migrated, so some requests or background jobs may fail for those minutes. Sidekiq retries failed jobs.
  * If the update fails and rolls back, the Redis/Valkey data is kept and the 2.8.0 instance keeps running. If the Valkey upgrade had already happened, the rollback leaves the replication group and its Valkey parameter group in place. CloudFormation then reports `RedisValkeyParameterGroup` as DELETE_FAILED, but the stack still ends in UPDATE_ROLLBACK_COMPLETE. Retrying the update adopts the group. After that you can delete the old, now unused parameter group. If migrations had already run, restore the snapshot before retrying.
  * Our test with a small server took 22 minutes, with every health check answering 200 throughout. We also tested an update that failed and rolled back after the Valkey upgrade had started, followed by a retry. Posts, follows, home feeds, a scheduled poll-end job and Sidekiq's counters all survived, and new posts reached followers' feeds afterwards.
* After the update:
  * Users who haven't visited since your server ran Mastodon 4.3 are logged out once, because 4.7 dropped pre-4.3 session cookies.
  * You don't need to run anything: migrations run at boot, and home feeds are kept.
* Cost: Valkey nodes cost 20% less than Redis OSS nodes of the same type. The update also adds two small Lambda functions, which run only during stack operations.

**Changes**

* Upgrade Mastodon from 4.6.14 to 5.0.4: new web interface, relay controls, a Server Health admin page, and more. See the [5.0.0 release notes](https://github.com/mastodon/mastodon/releases/tag/v5.0.0) and the 4.7.0 notes.
  * Security: 5.0.2 fixes a search indexing denial of service. 5.0.3 fixes an FEP-8b32 EdDSA proof bypass (high), LDAP/PAM logins bypassing WebAuthn 2FA (high), and canonical email blocks not normalizing domains (moderate).
  * Removed upstream: `tootctl accounts fix-duplicate`, the settings Discovery area, and `vapid_key` in the Application API entity. Account registration through `POST /api/v1/accounts` is deprecated.
  * Ruby 4.0.10 and Node.js 24 are unchanged. Assets are recompiled in the AMI.
* ElastiCache: Redis OSS 7.0 -> Valkey 8.2, upgraded in place (oe-patterns-cdk-common 4.11.0 `ElasticacheValkey`). The template keeps the existing `RedisCluster` resource and adds:
  * `RedisReplicationGroup`, a custom resource that wraps the cluster in a single-node replication group, upgrades it to Valkey, and applies later `RedisClusterCacheNodeType` changes. The stack update can return while a resize is still finishing.
  * `RedisValkeyParameterGroup`, still with `maxmemory-policy noeviction`.
  * `RedisClusterNodeTypePin`, which keeps the original cluster's properties unchanged.
  * Two small Lambda functions behind these custom resources.
  * If a 3.0.0 update rolls back, the original cluster and its data are kept, and the 2.8.0 instance keeps working, on Valkey if the upgrade had already happened. Retrying the update picks up where it left off.
  * New stacks go through the same steps.
* Upgrade oe-patterns-cdk-common 4.8.0 -> 4.11.0. 4.9.0 cuts the system log group's retention from 2 years to 90 days, so on update CloudWatch expires system log events older than 90 days (boot, syslog, auth.log). App logs keep 2 years.
* Security hardening: `/opt/oe/patterns/secret.json` and `instance.json` are created root-only, and `/home/mastodon/live/.env.production` is `root:mastodon` mode 0640. Before, they were world-readable on the instance.
* aws-marketplace-utilities packer scripts 1.11.0 -> 1.13.0
* Bump versioned AMI parameter to `AsgAmiIdv300`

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
