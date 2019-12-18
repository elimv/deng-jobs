{
"db_alias": "prod_repl",
"namespace": "dashboards",
"name": "pricing_correlation",
"columns": [
["snapshot_at", "date"],
["city", "text"],
["br_count", "int"],
["corr", "decimal(30,25)"],
["p_value", "decimal(30,25)"]
],
"metadata": {
"sortkey": "snapshot_at, city, br_count",
"distkey": "city"
}
}
