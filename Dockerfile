FROM 382627676829.dkr.ecr.us-east-1.amazonaws.com/deng-base:latest as deng-base
USER root

COPY requirements.txt /tmp/requirements.txt

RUN pip install --upgrade pip setuptools \
&& pip install -r /tmp/requirements.txt

RUN mkdir -p /var/src/sonder-deng/analysis \
    && mkdir -p /var/src/sonder-deng/src/data \
    && mkdir -p /var/src/sonder-deng/src/logs \
    && mkdir -p /var/src/sonder-deng/src/models \
    && mkdir -p /var/src/sonder-deng/src/macros \
    && mkdir -p /var/src/sonder-deng/src/tests

ADD . /var/src/sonder-deng/

ENV AWS_DEFAULT_REGION=us-east-1
ENV AWS_ACCESS_KEY_ID=AKIAI2DCP43DLOZGK6BQ
ENV AWS_SECRET_ACCESS_KEY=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
ENV CONFIG_ENV=prod

USER sonder
WORKDIR /var/src/deng-sql-controller