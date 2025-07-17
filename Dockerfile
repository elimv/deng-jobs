FROM python:3.11.4-slim AS base

ARG USERNAME="sonder"
ARG GROUP="sonder"
ARG USERID="10001"
ARG GROUPID="10001"

ARG POETRY_HTTP_BASIC_SONDER_USERNAME
ARG POETRY_HTTP_BASIC_SONDER_PASSWORD

ENV HOME=/home/$USERNAME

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
    sudo \
    unzip \
    jq \
    gnupg \
    locales
    
# install aws cli
RUN curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip" \
    && unzip awscliv2.zip \
    && ./aws/install


# add user to sudo after sudo is installed
RUN groupadd --gid $GROUPID $GROUP \
    && useradd --create-home --no-user-group --gid $GROUPID --groups sudo --uid $USERID $USERNAME

# Upgrade pip
ARG PIP_VERSION=21.2.4
RUN pip install --upgrade pip==${PIP_VERSION}

# Install poetry
ARG POETRY_VERSION=1.4.2
RUN POETRY_VERSION=${POETRY_VERSION} curl -sSL https://install.python-poetry.org | python -
ENV PATH $PATH:$HOME/.poetry/bin:$HOME/.local/bin

# Configure poetry to not use virtual environments
RUN poetry config virtualenvs.create false

WORKDIR /app
COPY pyproject.toml poetry.lock /app/

# Install python dependencies
RUN poetry install --without=dev --no-root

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

COPY . /app
# Now that we've copied our project we can install it
RUN poetry install --without=dev
RUN cd sql && dbt deps

RUN chown -R $USERNAME.$GROUP $HOME /app

RUN echo 'sonder     ALL=(ALL) NOPASSWD:ALL' >> /etc/sudoers

USER $USERNAME
