from python.bluesky.utils.aws import get_marriott_fdf_aws_credentials_from_env, get_s3_client
from python.bluesky.utils.destination_prefixes import (
    MARRIOTT_FDF_DESTINATION_PREFIX,
    MARRIOTT_SUPPLEMENTARY_DESTINATION_PREFIX,
    ORACLE_RNA_DESTINATION_PREFIX,
    generate_destination_key,
)

__all__ = [
    "get_marriott_fdf_aws_credentials_from_env",
    "get_s3_client",
    "generate_destination_key",
    "MARRIOTT_SUPPLEMENTARY_DESTINATION_PREFIX",
    "ORACLE_RNA_DESTINATION_PREFIX",
    "MARRIOTT_FDF_DESTINATION_PREFIX",
]
