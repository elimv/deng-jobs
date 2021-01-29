import json
import numpy as np
import os
import pandas as pd
import sys
from datetime import datetime
from dengbase import table_schema
from dengbase.sonder_snowflake import SonderSnowflake
from jinja2 import Template
from scipy.stats import spearmanr

from python.utils.get_file_path import get_relative_file_path

# from sonder_etl import snow_controller, table_schema

CONTROLLER = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="PROD_ETL",
    account="yq44389.us-east-1",
    role="DATA",
    database="prod_repl",
    schema="dashboards",
)
TODAYS_DATE = datetime.now().date()


def _read_file(dir_path, file_name):
    file_path = f"{dir_path}/{file_name}"
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)

    with open(file_path) as f:
        output = f.read()
    return output


def calculate_correlation_values(df):
    output_data = []
    skipped_rows = {}
    cities = df.city.unique()
    br_counts = df.br_count.unique()
    for city in cities:
        # filtering by city
        df_current_city = df[df["city"] == city]
        print(df_current_city)
        # filtering by br_count
        for br_count in br_counts:
            df_current_city_br_count = df_current_city[df_current_city["br_count"] == br_count]
            # Need atleast 90 days of data or else skipping calculating the rows
            if df_current_city_br_count.shape[0] < 90:
                continue
            print(df_current_city_br_count.adr.values)
            print(df_current_city_br_count.revpar.values)
            if (
                None in df_current_city_br_count.adr.values
                or None in df_current_city_br_count.revpar.values
            ):
                continue
            rank_corr = spearmanr(
                df_current_city_br_count.adr.values, df_current_city_br_count.revpar.values
            )
            if np.isnan(rank_corr[0]):
                corr = "null"
            else:
                corr = rank_corr[0]
            if np.isnan(rank_corr[1]):
                p_value = "null"
            else:
                p_value = rank_corr[1]
            output_data.append(
                ("'" + str(TODAYS_DATE) + "'", "'" + city + "'", br_count, corr, p_value)
            )
    return output_data


def query_revpar_adr_data():
    labels = ["city", "date", "br_count", "adr", "revpar"]
    query = _read_file("pricing_corr_score", "query.sql")
    query = Template(query).render(backfill=False)
    print(query)
    input_rows = CONTROLLER.execute(query).fetchall()
    df = pd.DataFrame.from_records(input_rows, columns=labels)
    return df


def write_to_snowflake(output_data):
    insert_query = _read_file("pricing_corr_score", "insert_query.sql")
    print(insert_query)
    for row in output_data:
        CONTROLLER.execute(insert_query.format(row[0], row[1], row[2], row[3], row[4]))
        print(insert_query.format(row[0], row[1], row[2], row[3], row[4]))


def main():
    schema_json = json.loads(_read_file("pricing_corr_score", "pricing_correlation_schema.json"))
    CONTROLLER.create_table(schema_json, "")
    df = query_revpar_adr_data()
    output_data = calculate_correlation_values(df)
    print(output_data)
    write_to_snowflake(output_data)


if __name__ == "__main__":
    main()
