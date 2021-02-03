import boto3
import logging
from datetime import datetime
from time import sleep

logging.basicConfig(level=logging.NOTSET)
logging.getLogger("botocore").setLevel(logging.CRITICAL)
logging.getLogger("urllib3").setLevel(logging.CRITICAL)

logger = logging.getLogger(__file__)

if __name__ == "__main__":
    client = boto3.client("s3")

    while True:
        try:
            client.list_buckets()
        except Exception as e:
            state = "FAILURE"
            logger.info(e)
        else:
            state = "SUCCESS"
        finally:
            logger.info(f"{state}:  {datetime.now():%Y-%m-%d %H:%M}")
            logger.info("-------------------------------")
            sleep(100)
