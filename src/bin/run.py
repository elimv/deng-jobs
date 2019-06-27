#!/usr/bin/env python3
# -*- coding: iso-8859-15 -*-
import os
import sys
import json
from datetime import datetime
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../lib')))
from base import Base
from util import Util
from sonder_snowflake import SonderSnowflake

util = Util()
ENV = os.environ['CONFIG_ENV']

def main(job_name, append, datetime):
    db = SonderSnowflake()
    table_schema_file = "src/resources/" + job_name + "/" + job_name + "_schema.json"
    sql_file = "src/resources/" + job_name + "/" + job_name + "_sql.sql"
    with open(table_schema_file, 'r') as f:
        table_schema = json.load(f)


    with open(sql_file, 'r') as f:
        select_query = util.safe_str(f.read())

    if datetime:
        select_query = util.ret_replaced_yyyymmdd(select_query, datetime)

    db_env = "_" + ENV if ENV != 'prod' else ''

    db.create_table(table_schema, db_env)

    if append:
        today = datetime if datetime else datetime.now().strftime("%Y-%m-%d")
        delete_query = """
            delete from {database}{db_env}.{schema}.{tablename}
            where {timestamp_field} = '{today}'
        """.format(
            database=table_schema['database'],
            db_env=db_env,
            schema=table_schema['schema'],
            tablename=table_schema['tablename'],
            timestamp_field=table_schema['timestamp_field'],
            today=today)
    else:
        delete_query = """
            truncat {database}{db_env}.{schema}.{tablename}
        """.format(
            database=table_schema['database'],
            db_env=db_env,
            schema=table_schema['schema'],
            tablename=table_schema['tablename'])

    #db.execute(delete_query)
    insert_query = """
        insert into {database}{db_env}.{schema}.{tablename}(
        {select_query}
        )
    """.format(
        database=table_schema['database'],
        db_env=db_env,
        schema=table_schema['schema'],
        tablename=table_schema['tablename'],
        select_query=select_query)

    try:
        db.execute(insert_query)
    finally:
        db.close()

if __name__ == '__main__':
    argvs = sys.argv
    table = argvs[1]
    append = argvs[2] if len(argvs) > 2 else False
    datetime = argvs[3] if len(argvs) > 3 else None
    main(table, append, datetime)
