#!/usr/bin/env bash

THIS_DIR=$(dirname ${BASH_SOURCE})

sonder_etl-snowflake-transform \
    --append \
    --robot_user bi_etl \
    --environment production \
    --param snapshot_yyyymmdd  ${1} \
    ${THIS_DIR}/query.sql \
    ${THIS_DIR}/table_schema.json
