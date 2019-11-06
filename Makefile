.PHONY: build start stop deploy

all: build start

docker-hub-login:
	$$(aws-vault exec sonder_prod -- aws ecr get-login --no-include-email --region us-east-1)

build: docker-hub-login
	docker build -t deng-jobs:local .

delete_stopped_containers:
	docker rm $$(docker ps -a -q)

delete_images:
	docker rmi $$(docker images -q)

clean: delete_images delete_stopped_containers

bash:
	docker run -it deng-jobs:local /bin/bash


