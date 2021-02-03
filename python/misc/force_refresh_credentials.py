import logging
from boto3 import Session
from botocore.credentials import RefreshableCredentials
from botocore.exceptions import ClientError
from botocore.session import get_session
from datetime import datetime, timedelta
from dateutil.tz import tzlocal
from time import sleep

logging.basicConfig(level=logging.NOTSET)
logging.getLogger("botocore").setLevel(logging.CRITICAL)
logging.getLogger("urllib3").setLevel(logging.CRITICAL)

logger = logging.getLogger(__file__)
TTL = 900


def get_credentials():
    session = Session(region_name="us-east-1")
    session_credentials = session.get_credentials().get_frozen_credentials()

    credentials = {
        "access_key": session_credentials.access_key,
        "secret_key": session_credentials.secret_key,
        "token": session_credentials.token,
        "expiry_time": (datetime.now(tzlocal()) + timedelta(seconds=TTL)).isoformat(),
    }
    return credentials


def poke_aws():
    try:
        credentials = get_credentials()

        refreshable_credentials = RefreshableCredentials.create_from_metadata(
            metadata=credentials, refresh_using=get_credentials, method="sts-assume-role"
        )

        session = get_session()
        session._credentials = refreshable_credentials

        session.set_config_variable("region", "us-east-1")

        auto_refresh_session = Session(botocore_session=session)

        s3 = auto_refresh_session.client("s3")
        s3.list_buckets()

    except ClientError as e:
        state = "FAILURE"
        logger.info(e)
    else:
        state = "SUCCESS"
        logger.info(credentials)
    finally:
        logger.info(f"{state}:  {datetime.now():%Y-%m-%d %H:%M}")
        logger.info("-------------------------------")
        sleep(100)


if __name__ == "__main__":
    while True:
        poke_aws()
