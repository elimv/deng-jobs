#!/bin/bash

set -ex

cd $HOME

curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install

sudo apt upgrade
sudo apt update
sudo apt install -y git



cd /app/sql
dbt clean

#Generate and push docs to server
dbt docs generate --profiles-dir .dbt --target circleci
aws s3 sync target s3://dbt-docs.data.sndr.to/deng-jobs --delete --acl bucket-owner-read

