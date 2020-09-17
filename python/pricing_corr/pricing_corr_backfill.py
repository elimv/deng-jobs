import os
import json
import click
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from scipy.stats import spearmanr
from jinja2 import Template
from dengbase.sonder_snowflake import SonderSnowflake

CONTROLLER = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                             password=os.environ['SNOWFLAKE_PASSWORD'],
                             warehouse='PROD_ETL',
                             account='yq44389.us-east-1',
                             role='PROD_WRITEREAD',
                             database='prod_repl',
                             schema='dashboards')
SCHEMA_PATH = 'pricing_corr_score/pricing_correlation_schema.json'


def read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


def create_tables():
    dir_path = os.path.dirname(os.path.realpath(__file__))
    schema_json = json.loads(read_file(dir_path, SCHEMA_PATH))
    CONTROLLER.create_table(schema_json, "", if_not_exists=True)


def calculate_correlation_values_all_dates(df):
    output_data = []
    skipped_rows = {}
    cities = df.city.unique()
    br_counts = df.br_count.unique()
    dates = df.date.unique()
    for current_date in dates:
        #current_date = str(current_date)
        date_df = df[df['date'] <= current_date]
        print(date_df.shape[0])
        for city in cities:
            #filtering by city
            df_current_city = date_df[date_df['city'] == city]
            #filtering by br_count
            for br_count in br_counts:
                df_current_city_br_count = df_current_city[
                    df_current_city['br_count'] == br_count]
                # Need atleast 90 days of data or else skipping calculating the rows
                # This filter might be useless since we have multiple rows for each day
                print(current_date, df_current_city_br_count.shape[0])
                if df_current_city_br_count.shape[0] < 90:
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
                output_data.append(("'" + str(current_date) + "'",
                                    "'" + city + "'", br_count, corr, p_value))
                print(("'" + str(current_date) + "'", "'" + city + "'",
                       br_count, corr, p_value))
    return output_data


def calculate_correlation_values(df, run_date):
    output_data = []
    skipped_rows = {}
    cities = df.city.unique()
    br_counts = df.br_count.unique()
    for city in cities:
        #filtering by city
        df_current_city = df[df['city'] == city]
        #filtering by br_count
        for br_count in br_counts:
            df_current_city_br_count = df_current_city[
                df_current_city['br_count'] == br_count]
            # Need atleast 90 days of data or else skipping calculating the rows
            if df_current_city_br_count.shape[0] < 90:
                continue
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
            output_data.append(("'" + str(run_date) + "'", "'" + city + "'",
                                br_count, corr, p_value))
    return output_data


def query_revpar_adr_data(run_date):
    labels = ['city', 'date', 'br_count', 'adr', 'revpar']
    with open('pricing_corr_score/query.sql') as f:
        query = f.read()
    query = Template(query).render(backfill=True, run_date=run_date)
    input_rows = CONTROLLER.execute(query).fetchall()
    df = pd.DataFrame.from_records(input_rows, columns=labels)
    return df


def write_to_snowflake(output_data):
    insert_query = None
    delete_query = None
    with open('pricing_corr_score/insert_query.sql') as f:
        insert_query = f.read()
    with open('pricing_corr_score/delete_query.sql') as f:
        delete_query = f.read()
    for row in output_data:
        delete_query = delete_query.format(row[0], row[1], row[2])
        insert_query = insert_query.format(row[0], row[1], row[2], row[3],
                                           row[4])
        CONTROLLER.execute(delete_query)
        CONTROLLER.execute(insert_query)


@click.argument('end_date', default="")
@click.argument('start_date', default="")
@click.command()
def main(start_date, end_date):
    if start_date == "" or end_date == "":
        end_date = datetime.now().date()
        start_date = (datetime.now() - timedelta(days=90)).date()
    while (start_date <= end_date):
        print("Working on {}".format(str(start_date)))
        create_tables()
        df = query_revpar_adr_data(start_date)
        output_data = calculate_correlation_values(df, start_date)
        write_to_snowflake(output_data)
        start_date = start_date + timedelta(days=1)


if __name__ == '__main__':
    main()
