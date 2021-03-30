from python.iadb.queries.registry import register_query


@register_query("market seasonality indices")
def get_market_seasonality_indices_query(**configurations: str) -> str:
    query = """
    SELECT
        city
        , br_count
        , month
        , seasonality_index
    FROM
        prod_repl.dragonfly_underwriting.seasonality_indices;
    """
    return query


@register_query("grant table permissions to role")
def grant_table_permissions_to_role(**configurations: str) -> str:
    sql = f"""
    GRANT {configurations["grant"]}
    ON TABLE {configurations["database"]}.ia_forecasting.{configurations["table"]}
    TO ROLE {configurations["role"]};
    """
    return sql


@register_query("grant table ownership to role")
def grant_table_ownerships_to_role(**configurations: str) -> str:
    sql = f"""
    GRANT OWNERSHIP
    ON TABLE {configurations["database"]}.ia_forecasting.{configurations["table"]}
    TO ROLE {configurations["role"]};
    """
    return sql


@register_query("swap tables")
def swap_sonder_performance_tables(**configurations: str) -> str:
    sql = f"""
    ALTER TABLE {configurations["database"]}.ia_forecasting.{configurations["destination_table"]}
    SWAP WITH {configurations["database"]}.ia_forecasting.{configurations["source_table"]};
    """
    return sql


@register_query("rename table")
def rename_table(**configurations: str) -> str:
    sql = f"""
    ALTER TABLE {configurations["database"]}.ia_forecasting.{configurations["old_table_name"]}
    RENAME TO {configurations["database"]}.ia_forecasting.{configurations["new_table_name"]};
    """
    return sql


@register_query("drop table")
def drop_table(**configurations: str) -> str:
    sql = f"""
    DROP TABLE IF EXISTS {configurations["database"]}.ia_forecasting.{configurations["table"]};
    """
    return sql
