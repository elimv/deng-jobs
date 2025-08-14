import pandas as pd
from datetime import date

from python.bluesky.ingest_to_snowflake import (
    _add_missing_columns_to_target,
    _get_table_schema,
    ingest_to_snowflake,
)
from python.bluesky.models.bluesky_report import Column
from tests.python.bluesky.conftest import assert_table_size


def test_get_table_schema_from_existing_table(
    set_up_testing_database,
    sonder_runner_snowflake,
    clear_loggers,
):
    snowflake_database, snowflake_schema = set_up_testing_database
    table_name = "TEST_SCHEMA_TABLE"
    table_fqn = f'"{snowflake_database}"."{snowflake_schema}"."{table_name}"'

    create_table_sql = f"""
    CREATE TABLE {table_fqn} (
        ID NUMBER(38,0),
        NAME VARCHAR(100),
        CREATED_DATE DATE,
        REVENUE FLOAT,
        IS_ACTIVE BOOLEAN
    )
    """
    sonder_runner_snowflake.execute(create_table_sql)

    schema = _get_table_schema(table_fqn)

    expected_schema = {
        "ID": "NUMBER(38,0)",
        "NAME": "VARCHAR(100)",
        "CREATED_DATE": "DATE",
        "REVENUE": "FLOAT",
        "IS_ACTIVE": "BOOLEAN",
    }

    assert schema == expected_schema
    assert len(schema) == 5
    assert all(key.isupper() for key in schema.keys())


def test_schema_evolution_add_new_columns_to_target(
    set_up_testing_database,
    sonder_runner_snowflake,
    clear_loggers,
):
    snowflake_database, snowflake_schema = set_up_testing_database
    target_table = "TEST_TARGET_TABLE"
    staging_table = "TEST_STAGING_TABLE"
    target_fqn = f'"{snowflake_database}"."{snowflake_schema}"."{target_table}"'
    staging_fqn = f'"{snowflake_database}"."{snowflake_schema}"."{staging_table}"'

    target_sql = f"""
    CREATE TABLE {target_fqn} (
        ID NUMBER(38,0),
        NAME VARCHAR(100),
        CREATED_DATE DATE
    )
    """
    sonder_runner_snowflake.execute(target_sql)

    staging_sql = f"""
    CREATE TABLE {staging_fqn} (
        ID NUMBER(38,0),
        NAME VARCHAR(100),
        CREATED_DATE DATE,
        REVENUE FLOAT,
        IS_ACTIVE BOOLEAN,
        DESCRIPTION VARCHAR(500)
    )
    """
    sonder_runner_snowflake.execute(staging_sql)

    initial_target_schema = _get_table_schema(target_fqn)
    assert len(initial_target_schema) == 3

    _add_missing_columns_to_target(target_fqn, staging_fqn)

    final_target_schema = _get_table_schema(target_fqn)
    staging_schema = _get_table_schema(staging_fqn)

    assert len(final_target_schema) == 6
    assert final_target_schema == staging_schema

    assert "REVENUE" in final_target_schema
    assert "IS_ACTIVE" in final_target_schema
    assert "DESCRIPTION" in final_target_schema
    assert final_target_schema["REVENUE"] == "FLOAT"
    assert final_target_schema["IS_ACTIVE"] == "BOOLEAN"
    assert final_target_schema["DESCRIPTION"] == "VARCHAR(500)"


def test_schema_evolution_no_new_columns_to_add(
    set_up_testing_database,
    sonder_runner_snowflake,
    clear_loggers,
):
    snowflake_database, snowflake_schema = set_up_testing_database
    target_table = "TEST_SAME_SCHEMA_TARGET"
    staging_table = "TEST_SAME_SCHEMA_STAGING"
    target_fqn = f'"{snowflake_database}"."{snowflake_schema}"."{target_table}"'
    staging_fqn = f'"{snowflake_database}"."{snowflake_schema}"."{staging_table}"'

    table_sql = """(
        ID NUMBER(38,0),
        NAME VARCHAR(100),
        CREATED_DATE DATE
    )"""

    sonder_runner_snowflake.execute(f"CREATE TABLE {target_fqn} {table_sql}")
    sonder_runner_snowflake.execute(f"CREATE TABLE {staging_fqn} {table_sql}")

    initial_target_schema = _get_table_schema(target_fqn)
    initial_staging_schema = _get_table_schema(staging_fqn)

    assert initial_target_schema == initial_staging_schema
    assert len(initial_target_schema) == 3

    _add_missing_columns_to_target(target_fqn, staging_fqn)

    final_target_schema = _get_table_schema(target_fqn)
    assert final_target_schema == initial_target_schema
    assert len(final_target_schema) == 3


def test_schema_evolution_preserves_existing_data_with_nulls(
    set_up_testing_database,
    sonder_runner_snowflake,
    clear_loggers,
):
    snowflake_database, snowflake_schema = set_up_testing_database
    target_table = "TEST_TARGET_WITH_DATA"
    staging_table = "TEST_STAGING_EXTENDED"
    target_fqn = f'"{snowflake_database}"."{snowflake_schema}"."{target_table}"'
    staging_fqn = f'"{snowflake_database}"."{snowflake_schema}"."{staging_table}"'

    target_sql = f"""
    CREATE TABLE {target_fqn} (
        ID NUMBER(38,0),
        NAME VARCHAR(100),
        CREATED_DATE DATE
    )
    """
    sonder_runner_snowflake.execute(target_sql)

    insert_data_sql = f"""
    INSERT INTO {target_fqn} (ID, NAME, CREATED_DATE) VALUES
    (1, 'Test Record 1', '2024-01-01')
    """
    sonder_runner_snowflake.execute(insert_data_sql)

    staging_sql = f"""
    CREATE TABLE {staging_fqn} (
        ID NUMBER(38,0),
        NAME VARCHAR(100),
        CREATED_DATE DATE,
        REVENUE FLOAT,
        DESCRIPTION VARCHAR(500),
        SCORE NUMBER(38,0),
        LAST_UPDATED DATE
    )
    """
    sonder_runner_snowflake.execute(staging_sql)

    initial_data = sonder_runner_snowflake.ret_query(f"SELECT * FROM {target_fqn} ORDER BY ID")
    expected_initial_data = [
        {
            "ID": 1,
            "NAME": "Test Record 1",
            "CREATED_DATE": date(2024, 1, 1),
        }
    ]
    assert len(initial_data) == 1
    assert initial_data == expected_initial_data

    _add_missing_columns_to_target(target_fqn, staging_fqn)

    insert_new_data_sql = f"""
    INSERT INTO {target_fqn}
    (ID, NAME, CREATED_DATE, REVENUE, DESCRIPTION, SCORE, LAST_UPDATED) VALUES
    (2, 'Test Record 2', '2024-01-02', 100.00, 'New record', 5, '2024-01-02')
    """
    sonder_runner_snowflake.execute(insert_new_data_sql)

    evolved_data = sonder_runner_snowflake.ret_query(f"SELECT * FROM {target_fqn} ORDER BY ID")
    expected_evolved_data = [
        {
            "ID": 1,
            "NAME": "Test Record 1",
            "CREATED_DATE": date(2024, 1, 1),
            "REVENUE": None,
            "DESCRIPTION": None,
            "SCORE": None,
            "LAST_UPDATED": None,
        },
        {
            "ID": 2,
            "NAME": "Test Record 2",
            "CREATED_DATE": date(2024, 1, 2),
            "REVENUE": 100.00,
            "DESCRIPTION": "New record",
            "SCORE": 5,
            "LAST_UPDATED": date(2024, 1, 2),
        },
    ]
    assert len(evolved_data) == 2
    assert evolved_data == expected_evolved_data

    final_schema = _get_table_schema(target_fqn)
    expected_columns = {
        "ID",
        "NAME",
        "CREATED_DATE",
        "REVENUE",
        "DESCRIPTION",
        "SCORE",
        "LAST_UPDATED",
    }
    assert set(final_schema.keys()) == expected_columns
    assert len(final_schema) == 7


def test_schema_evolution_with_new_columns_added_to_the_report_config(
    set_up_testing_database,
    sonder_runner_snowflake,
    clear_loggers,
    cli_runner,
    report_config_factory,
    mock_s3,
    monkeypatch,
):
    # Set up testing database
    snowflake_database, snowflake_schema = set_up_testing_database
    assert snowflake_database.startswith("BLUESKY_INGESTION_TEST")
    snowflake_table = "TEST_SCHEMA_EVOLUTION"

    # Set up old report config
    old_report_config = report_config_factory(
        name="test_schema_evolution",
        type="oracle_rna",
        source_bucket="sonder",
        destination_database=snowflake_database,
        destination_schema=snowflake_schema,
        destination_table=snowflake_table,
        columns=[
            Column(name="ID", type="number", description="Unique identifier"),
            Column(name="NAME", type="varchar", description="Record name"),
            Column(name="CREATED_DATE", type="date", description="Creation date"),
        ],
    )
    old_report_config.write_yaml_to_report_file_path()

    # create first report data to ingest
    old_data = pd.DataFrame(
        [
            {
                "ID": 1,
                "NAME": "Test Record 1",
                "CREATED_DATE": "2024-01-15",
            },
        ]
    )

    mock_s3.create_bucket(Bucket="sonder")
    old_report_date_str = date(2024, 1, 15).strftime("%Y-%m-%d")
    old_s3_key = f"oracle-rna/raw/{old_report_config.name}/{old_report_date_str}/{old_report_config.name}.csv"  # noqa: E501
    mock_s3.put_object(
        Bucket="sonder",
        Key=old_s3_key,
        Body=old_data.to_csv(index=False),
    )
    monkeypatch.setattr(
        "python.bluesky.ingest_to_snowflake._get_s3_key", lambda *args, **kwargs: old_s3_key
    )

    # ingest old report
    old_ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            old_report_config.name,
            "--report-type",
            "oracle_rna",
            "--report-date",
            old_report_date_str,
            "--environment",
            "development",
        ],
    )
    assert old_ingest_result.exit_code == 0

    # Set up new report config with new columns
    new_report_config = report_config_factory(
        name="test_schema_evolution",
        type="oracle_rna",
        source_bucket="sonder",
        destination_database=snowflake_database,
        destination_schema=snowflake_schema,
        destination_table=snowflake_table,
        columns=[
            Column(name="ID", type="number", description="Unique identifier"),
            Column(name="NAME", type="varchar", description="Record name"),
            Column(name="CREATED_DATE", type="date", description="Creation date"),
            Column(name="REVENUE", type="float", description="Revenue amount"),
            Column(name="DESCRIPTION", type="varchar", description="Record description"),
        ],
    )
    new_report_config.write_yaml_to_report_file_path()

    # create new report data to ingest
    new_data = pd.DataFrame(
        [
            {
                "ID": 2,
                "NAME": "Test Record 2",
                "CREATED_DATE": "2024-01-16",
                "REVENUE": 1500.50,
                "DESCRIPTION": "second test record for schema evolution",
            },
        ]
    )
    new_report_date_str = date(2024, 1, 16).strftime("%Y-%m-%d")
    new_s3_key = f"oracle-rna/raw/{new_report_config.name}/{new_report_date_str}/{new_report_config.name}.csv"  # noqa: E501
    mock_s3.put_object(
        Bucket="sonder",
        Key=new_s3_key,
        Body=new_data.to_csv(index=False),
    )
    monkeypatch.setattr(
        "python.bluesky.ingest_to_snowflake._get_s3_key", lambda *args, **kwargs: new_s3_key
    )

    new_ingest_result = cli_runner.invoke(
        ingest_to_snowflake,
        [
            "--report-name",
            new_report_config.name,
            "--report-type",
            "oracle_rna",
            "--report-date",
            new_report_date_str,
            "--environment",
            "development",
        ],
    )
    assert new_ingest_result.exit_code == 0
    assert_table_size(sonder_runner_snowflake, new_report_config.target_table_fqn, 2)
