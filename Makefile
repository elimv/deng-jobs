.PHONY: build start stop deploy

all: build start

docker-hub-login:
	$$(aws ecr get-login --no-include-email --region us-east-1)

build-dev: docker-hub-login
	docker build -t deng-python-jobs:dev .

build-latest: docker-hub-login
	docker build -t deng-python-jobs:latest .

start:
	#docker run puckel/docker-airflow python -c "from cryptography.fernet import Fernet; FERNET_KEY = Fernet.generate_key().decode(); print(FERNET_KEY)"
	docker-compose -f docker-compose-LocalExecutor.yml up -d

stop:
	docker-compose -f docker-compose-LocalExecutor.yml stop

restart: stop all

deploy:
	ansible-playbook ansible/deploy_dockercloud.yml --vault-password-file .vault_pass -e '@ansible/envs/production.yml'

kil:
	kill all running containers with docker kill $$(docker ps -q)

delete_stopped:
	docker rm $$(docker ps -a -q)

delete_all:
	docker rmi $$(docker images -q)

bash:
	docker run -it deng-python-jobs:latest /bin/bash

export1:
	export PATH=~/.local/bin:$$PATH
