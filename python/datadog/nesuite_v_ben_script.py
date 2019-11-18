import os
from sonder_snowflake import SonderSnowflake
import pandas as pd

SQL_QUERY = os.path.join(os.path.dirname(__file__), 'netsuite_v_ben_alert.sql')

# snowflake connection
dwh_snowflake = SonderSnowflake(database='dwh',
                                schema='core_data_models',
                                user=os.getenv('SNOWFLAKE_USER'),
                                password=os.getenv("SNOWFLAKE_PASSWORD"))


def sql_query_reader(file):
    nvb_query = open(file, 'r')
    sql_file = nvb_query.read()

    return sql_file


def main():
    data_pull = sql_query_reader(SQL_QUERY)
    for i in data_pull.pct_diff:
        if i < float(5.0) and i > float(-5.0):
            continue
        else:
            test_dict = dict(zip(data_pull.city, data_pull.pct_diff))
            for k, v in test_dict.items():
                if v >= 5.0 or v <= -5.0:
                    print(k, v)
            raise ValueError(
                "ALERT. There is greater than a 5 percent difference between Netsuite and BEN values for yesterday's date."
            )


if __name__ == "__main__":
    main()
