import os
from postgres_hook import PostgresHook

from python.rm_platform.base_rm_platform_aggregation import PricingAggregationJob

FLATBOOK_RO_DB = PostgresHook(
    login=os.environ['FLATBOOK_DB_USER'],
    password=os.environ['FLATBOOK_DB_PASSWORD'],
    host="flatbook-staging-1.c9kcyfjaks9s.us-east-1.rds.amazonaws.com",
    schema='d81cq7rd6tfo76',
    port="5432")

PRICING_DB = PostgresHook(
    login=os.environ['PRICING_DB_USER'],
    password=os.environ['PRICING_DB_PASSWORD'],
    host="sonder-pricing-staging.c9kcyfjaks9s.us-east-1.rds.amazonaws.com",
    schema='sonder_pricing_staging',
    port="5432")

PricingAggregationJob(
    flatbook_db=FLATBOOK_RO_DB,
    pricing_db=PRICING_DB,
    job_name="pricing_history",
    is_prod=True
).run()
