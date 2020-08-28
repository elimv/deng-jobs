import os
import sys
import json
from dengbase import table_schema
from dengbase.sonder_snowflake import SonderSnowflake
import numpy as np
import pandas as pd
from jinja2 import Template
from datetime import datetime
from scipy.stats import spearmanr
from dengbase.sonder_snowflake import SonderSnowflake
#from sonder_etl import snow_controller, table_schema

CONTROLLER = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                             password=os.environ['SNOWFLAKE_PASSWORD'],
                             warehouse='PROD_ETL',
                             account='yq44389.us-east-1',
                             role='PROD_WRITEREAD',
                             database='prod_repl',
                             schema='dashboards')
TODAYS_DATE = datetime.now().date()


def read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


def calculate_correlation_values(df):
    output_data = []
    skipped_rows = {}
    cities = df.city.unique()
    br_counts = df.br_count.unique()
    for city in cities:
        #filtering by city
        df_current_city = df[df['city'] == city]
        print(df_current_city)
        #filtering by br_count
        for br_count in br_counts:
            df_current_city_br_count = df_current_city[
                df_current_city['br_count'] == br_count]
            # Need atleast 90 days of data or else skipping calculating the rows
            if df_current_city_br_count.shape[0] < 90:
                continue
            print(df_current_city_br_count.adr.values)
            print(df_current_city_br_count.revpar.values)
            if (None in df_current_city_br_count.adr.values
                    or None in df_current_city_br_count.revpar.values):
                continue
            rank_corr = spearmanr(df_current_city_br_count.adr.values,
                                  df_current_city_br_count.revpar.values)
            if np.isnan(rank_corr[0]):
                corr = 'null'
            else:
                corr = rank_corr[0]
            if np.isnan(rank_corr[1]):
                p_value = 'null'
            else:
                p_value = rank_corr[1]
            output_data.append(("'" + str(TODAYS_DATE) + "'", "'" + city + "'",
                                br_count, corr, p_value))
    return output_data


def query_revpar_adr_data():
    labels = ['city', 'date', 'br_count', 'adr', 'revpar']
    with open('pricing_corr_score/query.sql') as f:
        query = f.read()
    query = Template(query).render(backfill=False)
    print(query)
    input_rows = CONTROLLER.execute(query).fetchall()
    df = pd.DataFrame.from_records(input_rows, columns=labels)
    return df


def write_to_snowflake(output_data):
    with open('pricing_corr_score/insert_query.sql') as f:
        insert_query = f.read()
        print(insert_query)
        for row in output_data:
            CONTROLLER.execute(
                insert_query.format(row[0], row[1], row[2], row[3], row[4]))
            print(insert_query.format(row[0], row[1], row[2], row[3], row[4]))


def main():
    schema_path = 'pricing_corr_score/pricing_correlation_schema.json'
    dir_path = os.path.dirname(os.path.realpath(__file__))
    schema_json = json.loads(read_file(dir_path, schema_path))
    CONTROLLER.create_table(schema_json, "")
    df = query_revpar_adr_data()
    output_data = calculate_correlation_values(df)
    print(output_data)
    write_to_snowflake(output_data)


if __name__ == '__main__':
    main()
