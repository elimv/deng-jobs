#!/bin/bash

set -ex

ENV_SECRET_NAME="prod/github/sshkey"

cd $HOME

curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install

sudo apt upgrade
sudo apt update
sudo apt install -y git

mkdir ~/.ssh
aws secretsmanager get-secret-value --secret-id="$ENV_SECRET_NAME" --output text --query SecretString --region us-east-1 > ~/.ssh/id_rsa

chmod 400 ~/.ssh/id_rsa

export GIT_SSH_COMMAND='ssh -i ~/.ssh/id_rsa  -o StrictHostKeyChecking=no'
git config --global url."ssh://git@github.com".insteadOf "https://github.com" || true
git config --global gc.auto 0 || true

cd /app/sql
dbt clean
echo 'Generate dbt dependencies'

#This section adds packages from dbt_doc_gen_packages to packages.yml and installs them using dbt deps.
mv /app/sql/packages.yml /app/sql/orig_packages.yml
touch /app/sql/packages.yml
merge-yaml /app/sql/orig_packages.yml /app/sql/dbt_doc_gen_packages.yml /app/sql/packages.yml
dbt deps --profiles-dir .dbt --target circleci

#Generate and push docs to server
dbt docs generate --profiles-dir .dbt --target circleci
aws s3 sync target s3://dbt-docs.data.sndr.to/ --delete --acl bucket-owner-read

#Removes the packages that were added earlier
rm /app/sql/packages.yml
mv /app/sql/orig_packages.yml /app/sql/packages.yml
