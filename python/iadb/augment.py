import pandas as pd
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake

from python.iadb import queries


def get_dataframe_from_database(
    sonder_snowflake: SonderSnowflake, query_name: str, **configurations: str
) -> pd.DataFrame:
    """Query snowflake database and construct a dataframe from the results

    :param sonder_snowflake: An active SonderSnowflake DB connection
    :param query_name: The name of the query to use
    :return: A pandas dataframe of the query results
        (Note: column names are converted to lower case)
    """
    logger.info("Getting data with query '%s", query_name)
    query = queries.get_query(query_name, **configurations)
    df = sonder_snowflake.query_to_df(query, column_name_tolower=True)
    return df
