import os
from dengbase.postgres_hook import PostgresHook

from python.rm_platform.archive.base_rm_platform_aggregation import PricingAggregationJob

FLATBOOK_RO_DB = PostgresHook(
    login=os.environ['FLATBOOK_DB_USER'],
    password=os.environ['FLATBOOK_DB_PASSWORD'],
    host="flatbook-secondary.db.eng.sonder.com",
    schema='***REMOVED***',
    port="5432")

PRICING_DB = PostgresHook(
    login=os.environ['PRICING_DB_USER'],
    password=os.environ['PRICING_DB_PASSWORD'],
    host="sonder-pricing-production.cuvrzqaoldzk.us-east-1.rds.amazonaws.com",
    schema='sonder_pricing_production',
    port="5432")

PricingAggregationJob(
    flatbook_db=FLATBOOK_RO_DB,
    pricing_db=PRICING_DB,
    job_name="availability_history",
    is_prod=True
).run()
