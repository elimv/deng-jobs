import os

BUCKET_NAMES = {
    "dev": "underwriting-data-dev",
    "staging": "underwriting-data-staging",
    "prod": "underwriting-data",
}


class Constants:
    sonder_unit_performance_s3_key = (
        "investment_analyst_database/sonder_forecasting/sonder-unit-performance.csv"
    )
    sonder_building_aggregation_s3_key = (
        "investment_analyst_database/sonder_forecasting/sonder-building-bed-sleep-aggregation.csv"
    )

    @property
    def bucket_name(self) -> str:
        environment_name = os.environ["CONFIG_ENV"]
        bucket_name = BUCKET_NAMES[environment_name.lower()]
        return bucket_name


CONSTANTS = Constants()
