#!/bin/bash

IMAGE_NAME=deng-jobs
AWS_ECR_REPO=382627676829.dkr.ecr.us-east-1.amazonaws.com/$IMAGE_NAME
WHERE="$1"
IMAGE_TAG="dev"

if [ $# -lt 1 ]
  then
    echo "Usage: build.sh (local|remote|aws)"
    exit 1
fi

if [ $WHERE == "local" ]; then
   docker build -t $IMAGE_NAME:$WHERE .
   docker save -o ./$IMAGE_NAME.img $IMAGE_NAME
   gzip -f $IMAGE_NAME.img

elif [ $WHERE == "aws" ]; then
   $(aws ecr get-login --no-include-email --region us-east-1)
   docker build -t $IMAGE_NAME:$IMAGE_TAG .
   docker tag $IMAGE_NAME:$IMAGE_TAG $AWS_ECR_REPO:$IMAGE_TAG
   docker push $AWS_ECR_REPO:$IMAGE_TAG
fi
