CREATE_FILE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS IDENTIFIER(%s)
(
    id NUMBER(38, 0) AUTOINCREMENT,
    pipedrive_file_id NUMBER(38, 0),
    deal_id NUMBER(38, 0),
    user_id NUMBER(38, 0),
    person_id NUMBER(38, 0),
    name VARCHAR(1024),
    s3_bucket VARCHAR(64),
    s3_key VARCHAR(512),
    sha256_file_hash VARCHAR(64),
    extracted_from_pipedrive_datetime DATETIME DEFAULT CURRENT_TIMESTAMP
)
"""

GET_S3_FILE_INFO_SQL = """
SELECT *
FROM PROD_REPL.PIPEDRIVE.FILE
WHERE remote_location = 's3' and active_flag = 1
"""


GET_NUMBER_OF_DOWNLOADED_FILES_SQL = """
SELECT
    COUNT(*) as "already_downloaded_count"
FROM IDENTIFIER(%s)
"""

GET_LIST_OF_FILE_IDS_AND_HASHES_SQL = """
SELECT
    pipedrive_file_id,
    sha256_file_hash
FROM IDENTIFIER(%s)
"""

INSERT_FILE_INFO_INTO_FILE_TABLE_SQL = """
INSERT INTO IDENTIFIER(%(table)s)
(
    pipedrive_file_id,
    deal_id,
    user_id,
    person_id,
    name,
    s3_bucket,
    s3_key,
    sha256_file_hash
)
SELECT
    %(pipedrive_file_id)s,
    %(deal_id)s,
    %(user_id)s,
    %(person_id)s,
    %(name)s,
    %(s3_bucket)s,
    %(s3_key)s,
    %(file_hash)s
"""
