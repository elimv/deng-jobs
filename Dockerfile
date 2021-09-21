FROM python:3.7-slim AS base

ARG USERNAME="sonder"
ARG GROUP="sonder"
ARG USERID="10001"
ARG GROUPID="10001"

ARG POETRY_HTTP_BASIC_SONDER_USERNAME
ARG POETRY_HTTP_BASIC_SONDER_PASSWORD
# A regression to poetry-core was released on Sept 18, 2021 that prevents poetry
# from installing packages from our private pypi repository. The temporary fix
# is to pin `poetry` to v1.1.7
# See https://github.com/python-poetry/poetry/issues/4085#issuecomment-923427494
ARG POETRY_VERSION=1.1.7

ENV HOME=/home/$USERNAME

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
    sudo \
    unzip \
    jq \
    locales

# add user to sudo after sudo is installed
RUN groupadd --gid $GROUPID $GROUP \
    && useradd --create-home --no-user-group --gid $GROUPID --groups sudo --uid $USERID $USERNAME


# Install poetry
RUN POETRY_VERION=${POETRY_VERSION} curl -sSL https://raw.githubusercontent.com/python-poetry/poetry/master/get-poetry.py | python -
ENV PATH $PATH:$HOME/.poetry/bin:$HOME/.local/bin
ENV PYTHONPATH $PYTHONPATH:$HOME/.local/lib/python3.7/site-packages

# Configure poetry to not use virtual environments
RUN poetry config virtualenvs.create false && poetry config virtualenvs.create false

# Install python dependencies
RUN poetry install --no-dev --no-root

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
RUN poetry install --no-dev

RUN chown -R $USERNAME.$GROUP $HOME /app

RUN echo 'sonder     ALL=(ALL) NOPASSWD:ALL' >> /etc/sudoers

USER $USERNAME

# USER $USERNAME

#
# FROM base as test
#
# USER $USERNAME
#
# # Install development dependencies
# RUN poetry install
#
# # Verify code
# RUN black .
# RUN isort .
# RUN pytest
