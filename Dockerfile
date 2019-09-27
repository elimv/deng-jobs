FROM 382627676829.dkr.ecr.us-east-1.amazonaws.com/deng-base:latest as deng-base
USER root

COPY requirements.txt /tmp/requirements.txt

RUN pip install --upgrade pip setuptools \
&& pip install -r /tmp/requirements.txt

RUN mkdir -p /var/src/deng-jobs/

ADD . /var/src/deng-jobs/
RUN chown -R sonder:sonder /var/src/deng-jobs/

# user sonder is created in the deng-base image
#
USER sonder
WORKDIR /var/src/deng-jobs