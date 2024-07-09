.PHONY: init

FETCH_AWS_CODEARTIFACT_CREDS_CMD = aws codeartifact get-authorization-token --domain sonder-prod --domain-owner 111664848662 --region us-east-1 --query authorizationToken --output text

install-python-dependencies:
	eval $$(sonder config aws sonder-dev/codeartifact-readonly); \
	POETRY_HTTP_BASIC_SONDER_USERNAME=aws \
	POETRY_HTTP_BASIC_SONDER_PASSWORD=$$($(FETCH_AWS_CODEARTIFACT_CREDS_CMD)) \
	poetry install

set-up-pre-commit:
	poetry run pre-commit install
	poetry run pre-commit install -c .pre-push-config.yaml -t pre-push

init: install-python-dependencies set-up-pre-commit
