import json

import aws_cdk as core
import pytest
import aws_cdk.assertions as assertions

from mastodon.mastodon_stack import MastodonStack


@pytest.fixture(scope="module")
def template():
    # synthesizing the stack is slow; every test only reads the template
    app = core.App()
    stack = MastodonStack(app, "mastodon")
    return assertions.Template.from_stack(stack)


def _launch_template_user_data_body(t):
    lts = t.find_resources("AWS::EC2::LaunchTemplate")
    assert len(lts) == 1
    user_data = next(iter(lts.values()))["Properties"]["LaunchTemplateData"]["UserData"]
    return user_data["Fn::Base64"]["Fn::Sub"][0]


def _instance_role_statements(t):
    role = t.find_resources("AWS::IAM::Role")["AsgInstanceRole"]
    return [
        statement
        for policy in role["Properties"].get("Policies", [])
        for statement in policy["PolicyDocument"]["Statement"]
    ]


def _actions(statement):
    actions = statement["Action"]
    return actions if isinstance(actions, list) else [actions]


def test_user_data_looks_up_redis_endpoint_at_boot(template):
    # The endpoint is looked up at boot (Fn::GetAtt can resolve to ""), from
    # the Valkey replication group, and only once it runs Valkey: Mastodon 5.0
    # needs Redis 7.2+.
    body = _launch_template_user_data_body(template)
    assert "describe-replication-groups" in body
    assert "--replication-group-id ${RedisReplicationGroup}" in body
    assert '[ "$REDIS_ENGINE" = "valkey" ]' in body
    assert "RedisEndpoint" not in body
    # on timeout it must fail the ASG's creation signal, not boot without Redis
    assert "--resource Asg " in body


def test_env_production_uses_looked_up_redis_endpoint(template):
    body = _launch_template_user_data_body(template)
    assert "REDIS_HOST=$REDIS_HOST\n" in body
    assert "REDIS_PORT=$REDIS_PORT\n" in body
    # the lookup must run before .env.production is written
    assert body.index("describe-replication-groups") < body.index("cat <<EOF > /home/mastodon/live/.env.production")


def test_instance_role_can_describe_its_replication_group(template):
    statements = [
        s for s in _instance_role_statements(template)
        if "elasticache:DescribeReplicationGroups" in _actions(s)
    ]
    assert len(statements) == 1
    assert statements[0]["Effect"] == "Allow"
    assert '{"Ref": "RedisReplicationGroup"}' in json.dumps(statements[0]["Resource"])


def test_redis_upgrades_to_valkey_in_place(template):
    # 2.x stacks have a Redis OSS 7.0 CacheCluster "RedisCluster". It must stay
    # exactly as it was (a changed Engine would replace it and lose the
    # Sidekiq queues); the Valkey upgrade happens on a replication group
    # wrapped around it.
    cluster = template.find_resources("AWS::ElastiCache::CacheCluster")["RedisCluster"]["Properties"]
    assert cluster["Engine"] == "redis"
    assert cluster["EngineVersion"] == "7.0"
    # the replication group is a custom resource that deletes the group with
    # RetainPrimaryCluster, so a rolled-back update keeps RedisCluster
    assert template.find_resources("AWS::ElastiCache::ReplicationGroup") == {}
    group = template.find_resources("Custom::ValkeyReplicationGroup")["RedisReplicationGroup"]["Properties"]
    assert group["PrimaryClusterId"] == {"Ref": "RedisCluster"}
    assert group["EngineVersion"] == "8.2"
    pg = template.find_resources("AWS::ElastiCache::ParameterGroup")["RedisValkeyParameterGroup"]["Properties"]
    assert pg["Properties"] == {"maxmemory-policy": "noeviction"}


def test_asg_creation_policy_covers_valkey_wait_and_migrations(template):
    # 30 minutes for the Valkey wait plus 30 for the boot and database migrations
    asg = template.find_resources("AWS::AutoScaling::AutoScalingGroup")["Asg"]
    timeout = asg["CreationPolicy"]["ResourceSignal"]["Timeout"]
    assert timeout == "PT60M"


def test_secret_files_are_written_root_only(template):
    # /opt/oe/patterns/secret.json and instance.json hold the database and
    # instance credentials; they must be created under umask 077
    body = _launch_template_user_data_body(template)
    umask_at = body.index("umask 077")
    assert umask_at < body.index("> /opt/oe/patterns/secret.json")
    assert umask_at < body.index("> /opt/oe/patterns/instance.json")
    # and the umask is restored before anything else is written
    assert body.index("> /opt/oe/patterns/instance.json") < body.index("umask 022")


def test_env_production_is_not_world_readable(template):
    # .env.production holds SECRET_KEY_BASE, OTP_SECRET, DB_PASS, SMTP and S3
    # credentials; it is created root:mastodon 0640 before it is written
    body = _launch_template_user_data_body(template)
    create = "install -m 0640 -o root -g mastodon /dev/null /home/mastodon/live/.env.production"
    assert create in body
    assert body.index(create) < body.index("cat <<EOF > /home/mastodon/live/.env.production")
