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
    # CloudFormation can create the launch template before the cache cluster
    # has an endpoint; ${RedisCluster.RedisEndpoint.Address} then resolves to
    # "" and Mastodon boots with an empty REDIS_HOST.
    body = _launch_template_user_data_body(template)
    assert "describe-cache-clusters" in body
    assert "RedisEndpoint" not in body
    # on timeout it must fail the ASG's creation signal, not boot without Redis
    assert "--resource Asg " in body


def test_env_production_uses_looked_up_redis_endpoint(template):
    body = _launch_template_user_data_body(template)
    assert "REDIS_HOST=$REDIS_HOST\n" in body
    assert "REDIS_PORT=$REDIS_PORT\n" in body
    # the lookup must run before .env.production is written
    assert body.index("describe-cache-clusters") < body.index("cat <<EOF > /home/mastodon/live/.env.production")


def test_instance_role_can_describe_its_redis_cluster(template):
    statements = [
        s for s in _instance_role_statements(template)
        if "elasticache:DescribeCacheClusters" in _actions(s)
    ]
    assert len(statements) == 1
    assert statements[0]["Effect"] == "Allow"
    assert '{"Ref": "RedisCluster"}' in json.dumps(statements[0]["Resource"])


def test_asg_creation_policy_covers_redis_wait(template):
    # 15 minutes for the Mastodon boot plus up to 5 minutes waiting for Redis
    asg = template.find_resources("AWS::AutoScaling::AutoScalingGroup")["Asg"]
    timeout = asg["CreationPolicy"]["ResourceSignal"]["Timeout"]
    assert timeout == "PT20M"
