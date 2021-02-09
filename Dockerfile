FROM python:3.7-slim

ARG POETRY_HTTP_BASIC_SONDER_USERNAME
ARG POETRY_HTTP_BASIC_SONDER_PASSWORD

RUN addgroup --gid 10001 sonder \
    && adduser --disabled-password --home "/home/sonder" --ingroup sonder --uid 10001 sonder

RUN mkdir -p /home/sonder
ENV HOME=/home/sonder

WORKDIR /app
COPY pyproject.toml poetry.lock /app/
ENV BUILD_DEPS="freetds-dev libkrb5-dev libsasl2-dev libssl-dev libffi-dev libpq-dev git"

RUN apt-get update -yqq \
    && apt-get upgrade -yqq \
    && apt-get install -yqq --no-install-recommends \
    $BUILD_DEPS \
    freetds-bin \
    build-essential \
    default-libmysqlclient-dev \
    apt-utils \
    vim \
    curl \
    rsync \
    netcat \
    locales


# Install poetry
RUN curl -sSL https://raw.githubusercontent.com/python-poetry/poetry/master/get-poetry.py | python -
ENV PATH $PATH:$HOME/.poetry/bin

# Configure poetry to not use virtual environments
RUN poetry config virtualenvs.create false

# Install python dependencies
RUN poetry install --no-dev

# Clean up
RUN apt-get purge --auto-remove -yqq $BUILD_DEPS \
    && apt-get autoremove -yqq --purge \
    && apt-get clean \
    && rm -rf \
    /var/lib/apt/lists/* \
    /tmp/* \
    /var/tmp/* \
    /usr/share/man \
    /usr/share/doc \
    /usr/share/doc-base

COPY --chown=sonder . /app
USER sonder
