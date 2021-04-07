from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import os

DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="DATA",
    database="dwh",
    schema="demand360",
)

print("starting to update date format in DWH.DEMAND360.CAPACITY")
print("creating temp table with formatted date ...")
DWH.execute(
    """
    create or replace table dwh.staging.capacity_temp as
    (select * from dwh.demand360.capacity where 1=0);
        """
)
DWH.execute(
    """INSERT INTO dwh.staging.capacity_temp
  (
    SELECT property_id
         , start_date
         , end_date
         , capacity
         , file_ref_datetime_str
         , dw_load_date
      FROM (
        SELECT property_id
             , start_date
             , end_date
             , capacity
             , file_ref_datetime_str
             , dw_load_date
             , ROW_NUMBER() OVER (
          PARTITION BY property_id
            , start_date
            , end_date
            , capacity
            , file_ref_datetime_str
            , dw_load_date
          ORDER BY dw_load_date DESC
          ) AS rn
          FROM (
            SELECT property_id
                 , CASE
                     WHEN LEFT(TO_CHAR(start_date), 2) = '00'
                       THEN TO_DATE('20' || RIGHT(TO_CHAR(start_date), 8))
                     ELSE TO_DATE(TO_CHAR(start_date))
                   END AS start_date
                 , CASE
                     WHEN LEFT(TO_CHAR(end_date), 2) = '00'
                       THEN TO_DATE('20' || RIGHT(TO_CHAR(end_date), 8))
                     ELSE TO_DATE(TO_CHAR(end_date))
                   END AS end_date
                 , capacity
                 , file_ref_datetime_str
                 , dw_load_date
              FROM dwh.demand360.capacity
          )
      )
      WHERE rn = 1
  );"""
)

print("deleting records from DWH.DEMAND360.CAPACITY")
DWH.execute(
    """
    delete from dwh.demand360.capacity where 1=1;
        """
)

print("inserting records from temp table to DWH.DEMAND360.CAPACITY")
DWH.execute(
    """
    insert into dwh.demand360.capacity
    (select
        property_id,
        start_date,
        end_date,
        capacity,
        file_ref_datetime_str,
        dw_load_date
     from dwh.staging.capacity_temp);
        """
)
print("inserted formatted records into DWH.DEMAND360.CAPACITY")

print("deleting temp table")
DWH.execute(
    """
    delete from dwh.staging.capacity_temp where 1=1;
        """
)
print("completed updating DWH.DEMAND360.CAPACITY")
