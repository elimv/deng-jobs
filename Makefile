.PHONY: env-up clean

docker-hub-login:
	$$(aws-vault exec sonder_prod -- aws ecr get-login --no-include-email --region us-east-1)

delete_stopped_containers:
	docker rm $$(docker ps -a -q)

delete_images:
	docker rmi $$(docker images -q)

clean: delete_images delete_stopped_containers

env-up:
	docker build --build-arg POETRY_HTTP_BASIC_SONDER_USERNAME --build-arg POETRY_HTTP_BASIC_SONDER_PASSWORD -t deng-jobs:local .
	docker run -it --rm -u sonder -v ${HOME}/.aws:/home/sonder/.aws --env-file .env -w /app deng-jobs:local /bin/bash
	#docker run -it --rm  -v ${HOME}/.aws:/home/sonder/.aws --env-file .env -w /app deng-jobs:local /bin/bash

init: export POETRY_HTTP_BASIC_SONDER_USERNAME=${ARTIFACTORY_EMAIL}
init: export POETRY_HTTP_BASIC_SONDER_PASSWORD=${ARTIFACTORY_API_KEY}
init:
	poetry install
	pre-commit install
	pre-commit install -c .pre-push-config.yaml -t pre-push
