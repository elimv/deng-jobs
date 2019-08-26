#!/bin/bash

IMAGE_NAME=deng-sql-controller
AWS_ECR_REPO=382627676829.dkr.ecr.us-east-1.amazonaws.com/$IMAGE_NAME


if [ $# -lt 1 ]
  then
    echo "Usage: build.sh (local|remote|aws)"
    exit 1
fi

WHERE="$1"

## set these when building without circleci
# CIRCLE_BRANCH="wip"
# CIRCLE_SHA1="dev"

rm -rf src/

mkdir -p src/resources
mkdir -p src/bin

cp -rp ../src/resources/* src/resources/
cp -rp ../src/bin/* src/bin/

echo '#!/bin/bash
set -e
exec "$@"' > src/exec.sh
chmod +x src/exec.sh

if [ $WHERE == "local" ]; then
   docker build -t $IMAGE_NAME:$WHERE .
   #docker build -t sonder-deng --memory-swap -1 .
   docker save -o ./$IMAGE_NAME.img $IMAGE_NAME
   gzip -f $IMAGE_NAME.img

elif [ $WHERE == "aws" ]; then
   $(aws ecr get-login --no-include-email --region us-east-1)
   if [ $CIRCLE_BRANCH == "master" ]; then
     IMAGE_TAG="latest"
   else
     IMAGE_TAG=$CIRCLE_SHA1
   fi
   docker build -t $IMAGE_NAME:$IMAGE_TAG .
   docker tag $IMAGE_NAME:$IMAGE_TAG $AWS_ECR_REPO:$IMAGE_TAG
   docker push $AWS_ECR_REPO:$IMAGE_TAG
fi
