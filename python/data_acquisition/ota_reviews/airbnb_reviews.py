import json
import os
import uuid
from datetime import datetime
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util

from python.snowflake_default_config import get_snowflake_default_config

snowflake_default_config = get_snowflake_default_config()

LOG = Util.get_logger(__name__)


def process_file(file_name: str, output_file_name: str) -> int:
    """
    At this point, the file format is still being worked on by the upstream team.

    The test file, however has this format:
    {"reviews": {[],[]}}
    {"reviews": {[],[]}}
    {"reviews": {[],[]}}

    Upstream may put each line of json struct in its own file,
    at which time we need to change how the file is read here.
    That should be a simple change of reading the entire file using json.load.

    This should strip the "reviews" key and only write the top level arrays.
    :param file_name: Input file name that's already downloaded.
    :param output_file_name: Output file name

    :return: The number of reviews that were written to the output file
    """

    all_reviews = []

    with open(file_name, "r") as f:
        lines = f.readlines()

    for line in lines:
        data = json.loads(line)
        all_reviews.extend(data.get("reviews", []))

    with open(output_file_name, "w") as f:
        json.dump(all_reviews, f)

    return len(all_reviews)


def download_and_process_files(s3, raw_file_bucket, keys):

    ret = []
    for e in keys:
        key = str(e)
        # download the file
        if not key.endswith(".json"):
            continue

        # get the file name
        file_name = key.split("/")[-1]
        downloaded_file = os.path.join("/tmp/reviews/", file_name)
        s3.download_file(bucket_name=raw_file_bucket, key=key, download_file=downloaded_file)
        LOG.info(f"downloaded file at {downloaded_file}")

        output_file_name = os.path.join("/tmp/reviews/processed", file_name)
        size = process_file(downloaded_file, output_file_name)

        ret.append((output_file_name, size))

    return ret


def ingest_file(
    sf,
    processed_file_name,
    database,
    schema,
    staging_table_name,
    final_table_name,
    start_time,
    job_id,
):

    sql_put = f"put file:///{processed_file_name} @{database}.{schema}.airbnb_review_stage"

    processed_file_name_only = processed_file_name.split("/")[-1]

    sf.execute(sql_put)

    # create a temp table
    sql_create = f"""create or replace table {database}.{schema}.{staging_table_name}
    (PROPERTY_ID NUMBER(38,0),
     VALUE_RATING NUMBER(38,0),
     EXPIRES_AT DATE,
     FIRST_COMPLETED_AT DATE,
     HIDDEN VARCHAR(16777216),
     ID VARCHAR(16777216),
     IS_REVIEWEE_RECOMMENDED VARCHAR(16777216),
     LISTING_ID VARCHAR(16777216),
     OVERALL_RATING NUMBER(38,0),
     PRIVATE_FEEDBACK VARCHAR(16777216),
     PUBLIC_REVIEW VARCHAR(16777216),
     RESERVATION_CONFIRMATION_CODE VARCHAR(16777216),
     RESPONDED_AT DATE,
     REVIEWEE_ID VARCHAR(16777216),
     REVIEWEE_RESPONSE VARCHAR(16777216),
     REVIEWEE_ROLE VARCHAR(16777216),
     REVIEWER_ID VARCHAR(16777216),
     REVIEWER_ROLE VARCHAR(16777216),
     SUBMITTED VARCHAR(16777216),
     SUBMITTED_AT DATE,
     CAT_RATINGS VARIANT,
     ACCURACY_RATING NUMBER(38,0),
     CHECKIN_RATING NUMBER(38,0),
     CLEANLINESS_RATING NUMBER(38,0),
     COMMUNICATION_RATING NUMBER(38,0),
     LOCATION_RATING NUMBER(38,0))
    as select parse_json($1):listing_id as property_id,
              parse_json($1):value_rating as value_rating,
              parse_json($1):expires_at as expires_at,
              parse_json($1):first_completed_at as first_completed_at,
              parse_json($1):hidden as hidden,
              parse_json($1):id as id,
              parse_json($1):is_reviewee_recommended,
              parse_json($1):listing_id as listing_id,
              parse_json($1):overall_rating as overall_rating,
              parse_json($1):private_feedback as private_feedback,
              parse_json($1):public_review as public_review,
              parse_json($1):reservation_confirmation_code as reservation_confirmation_code,
              parse_json($1):responded_at as responded_at,
              parse_json($1):reviewee_id as reviewee_id,
              parse_json($1):reviewee_response as reviewee_response,
              parse_json($1):reviewee_role as reviewee_role,
              parse_json($1):reviewer_id as reviewer_id,
              parse_json($1):reviewer_role as reviewer_role,
              parse_json($1):submitted as submitted,
              parse_json($1):submitted_at as submitted_at,
              parse_json($1):category_ratings as cat_ratings,
              NULL,
              NULL,
              NULL,
              NULL,
              NULL
    from @{database}.{schema}.airbnb_review_stage/{processed_file_name_only}.gz vm"""

    sf.execute(sql_create)

    sql_temp = f"""
        create or replace table {database}.{schema}.temp
        (
            id number
            , category varchar(256)
            , rating number
        )
        as
        select id,
               vm.value:category,
               vm.value:rating
        from {database}.{schema}.{staging_table_name},
            lateral flatten(input => cat_ratings) vm
    """

    sf.execute(sql_temp)

    sql_pivot = f"""
        update {database}.{schema}.{staging_table_name} s
        set s.location_rating = t.location_rating
          , s.cleanliness_rating = t.cleanliness_rating
          , s.checkin_rating = t.checkin_rating
          , s.communication_rating = t.communication_rating
          , s.accuracy_rating = t.accuracy_rating
          from (
            select *
              from {database}.{schema}.temp
                pivot (sum(rating) for category in
                  ('location', 'cleanliness', 'checkin', 'communication', 'accuracy'))
                as p (
                      ID
                      , location_rating
                      , cleanliness_rating
                      , checkin_rating
                      , communication_rating
                      , accuracy_rating
                  )
          ) AS t
          where s.id = t.id
    """

    sf.execute(sql_pivot)

    sql_final = f"""insert into {database}.{schema}.{final_table_name}
                select '{start_time}', '{job_id}',
                PROPERTY_ID, VALUE_RATING, EXPIRES_AT, FIRST_COMPLETED_AT, HIDDEN,
                ID, IS_REVIEWEE_RECOMMENDED, LISTING_ID, OVERALL_RATING, PRIVATE_FEEDBACK,
                PUBLIC_REVIEW, RESERVATION_CONFIRMATION_CODE, RESPONDED_AT, REVIEWEE_ID,
                REVIEWEE_RESPONSE, REVIEWEE_ROLE, REVIEWER_ID, REVIEWER_ROLE, SUBMITTED,
                SUBMITTED_AT, ACCURACY_RATING, CHECKIN_RATING, CLEANLINESS_RATING,
                COMMUNICATION_RATING, LOCATION_RATING FROM {database}.{schema}.{staging_table_name}
                """

    sf.execute(sql_final)


def log_exit(log_data, database, job_id, status):

    job_data = json.dumps(log_data)
    end_time = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    LOG.info(f"End time = {end_time}")
    LOG.info(f"job_data = {job_data}")

    sql_update = f"""update {database}.monitoring.data_job_history set end_time='{end_time}',
                               job_data = parse_json('{job_data}'), status='{status}'
                               where job_id = '{job_id}' """

    return sql_update


def main():

    start_time = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    start_date = datetime.utcnow().strftime("%Y-%m-%d")

    raw_file_bucket = os.getenv("AIRBNB_REVIEW_BUCKET")
    LOG.info(f"bucket = {raw_file_bucket}")

    database = os.getenv("AIRBNB_DATABASE")
    schema = os.getenv("AIRBNB_SCHEMA")
    staging_table_name = "AIRBNB_REVIEW_STAGING"
    final_table_name = "airbnb_review"
    airbnb_review_format = "airbnb_review_format"
    role = "dwh_writeread"

    s3 = S3Hook()

    sf = SonderSnowflake(
        warehouse="data_etl",
        account="yq44389.us-east-1",
        role=role,
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        schema=snowflake_default_config.schema,
        database=snowflake_default_config.database,
    )

    job_id = str(uuid.uuid4())

    sql_log = f"""
        insert into {database}.monitoring.data_job_history
            (job_date, job_id, start_time, end_time, job_name, record_count, job_data, status)
              values (
                       '{start_time}'
                       , '{job_id}'
                       , '{start_time}'
                       , NULL
                       , 'airbnb_review_ingestion'
                       , 0
                       , NULL
                       , 'incomplete'
                      )
        """

    sf.execute(sql_log)

    # do we have a new file on S3?
    keys = s3.list_keys(raw_file_bucket, prefix="airbnb/raw")

    # create a temp directory
    os.makedirs("/tmp/reviews/processed")

    log_data = {"stats": []}

    fileinfo = download_and_process_files(s3, raw_file_bucket, keys)

    LOG.info(f"Start time = {start_time}")

    # create stage
    sql_create_stage = f"""create or replace temporary stage {database}.{schema}.airbnb_review_stage
    file_format = {database}.{schema}.{airbnb_review_format}"""

    sf.execute(sql_create_stage)
    sf.execute(f"""grant read on stage {database}.{schema}.airbnb_review_stage to role {role}""")
    sf.execute(f"""grant write on stage {database}.{schema}.airbnb_review_stage to role {role}""")

    for f in fileinfo:

        try:
            ingest_file(
                sf, f[0], database, schema, staging_table_name, final_table_name, start_time, job_id
            )

            file_data = {"file_name": f[0], "size": f[1]}
            log_data["stats"].append(file_data)

            file_name = f[0].split("/")[-1]
            source_bucket_key = "airbnb/raw/" + file_name
            dest_bucket_key = "airbnb/archive/" + start_date + "/" + file_name
            s3.copy(source_bucket_key, dest_bucket_key, raw_file_bucket, raw_file_bucket)
            response = s3.delete_objects(raw_file_bucket, source_bucket_key)
            LOG.info(response)

        except Exception as e:

            LOG.error(e)

            sql_update = log_exit(log_data, database, job_id, "failure")

            LOG.info(sql_update)
            sf.execute(sql_update)

            raise e

    sql_update = log_exit(log_data, database, job_id, "complete")

    LOG.info(sql_update)
    sf.execute(sql_update)


if __name__ == "__main__":
    main()
