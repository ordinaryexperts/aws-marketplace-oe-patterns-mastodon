-include common.mk

update-common:
	wget -O common.mk https://raw.githubusercontent.com/ordinaryexperts/aws-marketplace-utilities/1.8.0/common.mk

deploy: build
	docker compose run -w /code/cdk --rm devenv cdk deploy \
	--require-approval never \
	--parameters AlbCertificateArn=arn:aws:acm:us-east-1:992593896645:certificate/943928d7-bfce-469c-b1bf-11561024580e \
	--parameters AlbIngressCidr=0.0.0.0/0 \
	--parameters AsgAmiIdv280=ami-0db2819c5c0d5e981 \
	--parameters AsgReprovisionString=20260730.1 \
	--parameters DnsHostname=mastodon-${USER}.dev.patterns.ordinaryexperts.com \
	--parameters DnsRoute53HostedZoneName=dev.patterns.ordinaryexperts.com \
	--parameters OpenSearchServiceCreateServiceLinkedRole="false" \
	--parameters Name="OE Mastodon" \
	--parameters SesCreateDomainIdentity=false

# Integration testing targets
test-integration: build
	docker compose run -w /code/test/integration --rm devenv pytest test_health.py -v

test-integration-health: build
	docker compose run -w /code/test/integration --rm devenv pytest test_health.py::TestMastodonHealth -v

test-integration-infrastructure: build
	docker compose run -w /code/test/integration --rm devenv pytest test_health.py::TestMastodonInfrastructure -v

test-integration-ui: build
	docker compose run -w /code/test/integration --rm devenv pytest test_workflows.py -m ui -v

test-integration-all: build
	docker compose run -w /code/test/integration --rm devenv pytest -v

test-unit: build
	docker compose run -w /code/cdk --rm devenv python3 -m pytest -v tests/unit
