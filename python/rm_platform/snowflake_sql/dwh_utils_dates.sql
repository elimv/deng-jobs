select
    dt,
    yyyymmdd,
    yyyy_mm_dd
from {{ dwh_db }}.utils.dates