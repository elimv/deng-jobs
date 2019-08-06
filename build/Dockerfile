FROM 382627676829.dkr.ecr.us-east-1.amazonaws.com/deng-base:latest
USER root

RUN apk update && apk upgrade
COPY requirements.txt /tmp/requirements.txt
RUN apk add --update --no-cache --virtual build-deps gcc python3-dev musl-dev postgresql-dev libc-dev linux-headers libxslt-dev libxml2-dev \
	&& apk add libffi-dev openssl-dev bash \
&& pip install --upgrade pip setuptools \
&& pip install -r /tmp/requirements.txt \
&& apk del build-deps


WORKDIR /var/src/sonder-deng
RUN mkdir -p /var/src/sonder-deng/src && mkdir -p /var/src/sonder-deng/src/resources
ADD src/bin /var/src/sonder-deng/src/bin/
ADD src/resources /var/src/sonder-deng/src/resources/


USER sonder
WORKDIR /var/src/sonder-deng