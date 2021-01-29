.PHONY: env-up clean

docker-hub-login:
	$$(aws-vault exec sonder_prod -- aws ecr get-login --no-include-email --region us-east-1)

delete_stopped_containers:
	docker rm $$(docker ps -a -q)

delete_images:
	docker rmi $$(docker images -q)

clean: delete_images delete_stopped_containers

env-up:
	docker build --build-arg GITHUB_TOKEN=$(GITHUB_TOKEN) -t deng-jobs:local .
	docker run -it --rm -v ${HOME}/.aws:/root/.aws --env-file .env -w /app deng-jobs:local /bin/bash

init:
	pip install -r requirements.txt
	pip install -r requirements-dev.txt
	pre-commit install
	pre-commit install -c .pre-push-config.yaml -t pre-push
