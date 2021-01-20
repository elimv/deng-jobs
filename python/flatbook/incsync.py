import os
import pandas as pd
from tabulate import tabulate


class IncrementalSync:
    def __init__(
        self,
        source_database,
        source_schema,
        target_database,
        target_schema,
        dwh_database,
        log,
        snowflake,
        pg,
        id,
    ):

        self.source_database = source_database or os.getenv("SOURCE_DATABASE")
        self.source_schema = source_schema or os.getenv("SOURCE_SCHEMA")
        self.target_database = target_database or os.getenv("DEST_DATABASE")
        self.target_schema = target_schema or os.getenv("DEST_SCHEMA")

        self.snowflake = snowflake

        self.dwh_database = dwh_database or os.getenv("DWH")

        self.LOG = log
        self.is_dry_run = True  # is_dry_run
        self.last_synced_time = "1970-01-01 00:00:00"  # last_synced_time
        self.id = id

        self.Postgres = pg

    def cleanup(self):
        self.snowflake.close()

    def __create_target_table(self):
        pass

    def _update_schema(self, table):

        # get the source columns and primary key from the source schema
        source_table_sql = "desc table {SOURCE_DATABASE}.{SOURCE_SCHEMA}.{TABLE}".format(
            SOURCE_DATABASE=self.source_database,
            SOURCE_SCHEMA=self.source_schema,
            TABLE=table.upper(),
        )

        source_columns = self.snowflake.query_to_df(source_table_sql)
        source_column_names = source_columns["name"].tolist()
        pkey = source_columns[source_columns["primary key"] == "Y"]["name"][0]

        # check if this table exists in the target db

        check_table_sql = (
            "select table_name "
            "from {TARGET_DATABASE}.information_schema.columns "
            "where table_schema='{TARGET_SCHEMA}' AND table_name = '{TABLE}'".format(
                TARGET_DATABASE=self.target_database,
                TARGET_SCHEMA=self.target_schema,
                TABLE=table.upper(),
            )
        )

        res = self.snowflake.ret_query(check_table_sql)

        # if table exists in target db
        if len(res) > 0:

            target_table_sql = "desc table {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE}".format(
                TARGET_DATABASE=self.target_database,
                TARGET_SCHEMA=self.target_schema,
                TABLE=table.upper(),
            )

            target_columns = self.snowflake.query_to_df(target_table_sql)

            # If the source cols are different from target, then drop the the target and recreate the target table
            # like source, and set the last_synced_time to epoch. This has the effect of selecting a large
            # set from the source when merging
            if not source_columns.equals(target_columns):
                self.LOG.info(
                    "{TABLE} schema doesn't match between source [{SOURCE_DATABASE}.{SOURCE_SCHEMA}] "
                    "and target [{TARGET_DATABASE}.{TARGET_SCHEMA}]".format(
                        TABLE=table.upper(),
                        SOURCE_DATABASE=self.source_database,
                        SOURCE_SCHEMA=self.source_schema,
                        TARGET_DATABASE=self.target_database,
                        TARGET_SCHEMA=self.target_schema,
                    )
                )
                drop_sql = "drop table {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE}".format(
                    TARGET_DATABASE=self.target_database,
                    TARGET_SCHEMA=self.target_schema,
                    TABLE=table.upper(),
                )
                if not self.is_dry_run:
                    self.snowflake.execute(drop_sql)
                else:
                    self.LOG.info("Skipping dropping table due to dry run.")

                create_table_sql = (
                    "create table {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE} "
                    "like {SOURCE_DATABASE}.{SOURCE_SCHEMA}.{TABLE}".format(
                        TARGET_DATABASE=self.target_database,
                        TARGET_SCHEMA=self.target_schema,
                        SOURCE_DATABASE=self.source_database,
                        SOURCE_SCHEMA=self.source_schema,
                        TABLE=table.upper(),
                    )
                )

                if not self.is_dry_run:
                    self.snowflake.execute(create_table_sql)
                    self.LOG.info("Recreate table: [{sql}]".format(sql=create_table_sql))
                else:
                    self.LOG.info(
                        "Skipping recreating table {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE}. [{sql}]".format(
                            TARGET_DATABASE=self.target_database,
                            TARGET_SCHEMA=self.target_schema,
                            TABLE=table.upper(),
                            sql=create_table_sql,
                        )
                    )

                SYNC_TABLE_MAP = {
                    "last_synced_time": "1970-01-01 00:00:00",
                    "columns": source_column_names,
                    "pkey": pkey,
                }

                def set_value(row_number, assigned_value):
                    return assigned_value[row_number]

                merged_res = source_columns.merge(target_columns, indicator=True, how="outer")
                dict = {"left_only": "source", "right_only": "target", "both": "both"}
                merged_res["merge"] = merged_res["_merge"].apply(set_value, args=(dict,))
                res = merged_res.loc[:, merged_res.columns != "_merge"]
                diff = res[res["merge"] != "both"]
                # TABLE_UPGRADE[self.table] = diff.T.to_dict()
                # self.LOG.info('table upgrade = {}'.format(json.dumps(TABLE_UPGRADE)))
            else:
                # check number of rows in the table. If # of rows = 0, set last_synced_time = epoch
                sql = "select count(*) as rowcount from {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE}".format(
                    TARGET_DATABASE=self.target_database,
                    TARGET_SCHEMA=self.target_schema,
                    TABLE=table.upper(),
                )

                res = self.snowflake.ret_query(sql)
                if res[0]["ROWCOUNT"] > 0:
                    SYNC_TABLE_MAP = {
                        "last_synced_time": self.last_synced_time,
                        "columns": source_column_names,
                        "pkey": pkey,
                    }
                else:
                    SYNC_TABLE_MAP = {
                        "last_synced_time": "1970-01-01 00:00:00",
                        "columns": source_column_names,
                        "pkey": pkey,
                    }

        # If table doesn't already exist, create it
        else:
            create_sql = (
                "create table if not exists {TARGET_DATABASE}.{TARGET_SCHEMA}.{table} "
                "like {SOURCE_DATABASE}.{SOURCE_SCHEMA}.{table}".format(
                    TARGET_DATABASE=self.target_database,
                    TARGET_SCHEMA=self.target_schema,
                    SOURCE_DATABASE=self.source_database,
                    SOURCE_SCHEMA=self.source_schema,
                    table=table.upper(),
                )
            )

            self.LOG.info(
                'Table "{TABLE}" doesn\'t exist in {TARGET_DATABASE}.{TARGET_SCHEMA}'.format(
                    TABLE=table.upper(),
                    TARGET_DATABASE=self.target_database,
                    TARGET_SCHEMA=self.target_schema,
                )
            )

            if not self.is_dry_run:
                self.snowflake.execute(create_sql)
                self.LOG.info(
                    "creating new table {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE}: [{sql}]".format(
                        TARGET_DATABASE=self.target_database,
                        TARGET_SCHEMA=self.target_schema,
                        TABLE=table.upper(),
                        sql=create_sql,
                    )
                )
            else:
                self.LOG.info(
                    "Skipping creating sql due to dry run. [{sql}]".format(sql=create_sql)
                )

            SYNC_TABLE_MAP = {
                "last_synced_time": "1970-01-01 00:00:00",
                "columns": source_column_names,
                "pkey": pkey,
            }

        self.LOG.info(
            "Table [{TABLE}] pkey = {PKEY}, last sync time used = {last_synced_time}".format(
                TABLE=table.upper(),
                PKEY=SYNC_TABLE_MAP["pkey"],
                last_synced_time=SYNC_TABLE_MAP["last_synced_time"],
            )
        )

        return SYNC_TABLE_MAP

    def _get_update_stmt(self, sync_table_map):
        return ",".join(['"' + x + '"=source."' + x + '"' for x in sync_table_map["columns"]])

    def _get_table_pkey(self, sync_table_map):
        return sync_table_map["pkey"]

    def _get_table_columns(self, sync_table_map):
        return ",".join(['"{}"'.format(x) for x in sync_table_map["columns"]])

    def _get_row_values(self, sync_table_map):
        return ",".join(['source."' + x + '"' for x in sync_table_map["columns"]])

    def _get_exec_result(self, sql):
        answer = []
        result = self.Postgres.conn.execute(sql)
        for r in result:
            answer.append(r)
        return answer

    def _create_view(self, table):

        source_col_query = (
            "select COLUMN_NAME, COLUMN_DEFAULT, IS_NULLABLE, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, "
            "CHARACTER_OCTET_LENGTH, NUMERIC_PRECISION, NUMERIC_PRECISION_RADIX "
            "FROM {SOURCE_DATABASE}.information_schema.columns "
            "where table_schema='{SOURCE_SCHEMA}' AND table_name = '{TABLE}' "
            "order by ORDINAL_POSITION".format(
                SOURCE_DATABASE=self.source_database.upper(),
                SOURCE_SCHEMA=self.source_schema.upper(),
                TABLE=table.upper(),
            )
        )

        source_schema = self.snowflake.query_to_df(source_col_query)

        target_col_query = (
            "select COLUMN_NAME, COLUMN_DEFAULT, IS_NULLABLE, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, "
            "CHARACTER_OCTET_LENGTH, NUMERIC_PRECISION, NUMERIC_PRECISION_RADIX "
            "FROM {TARGET_DATABASE}.information_schema.columns "
            "where table_schema='{TARGET_SCHEMA}' AND table_name = '{TABLE}' "
            "order by ORDINAL_POSITION".format(
                TARGET_DATABASE=self.target_database.upper(),
                TARGET_SCHEMA=self.target_schema.upper(),
                TABLE=table.upper(),
            )
        )

        target_schema = self.snowflake.query_to_df(target_col_query)

        # drop view if it already exists and schema is stale:
        if target_schema.shape[0] != 0 and not source_schema.equals(target_schema):

            drop_view_sql = "drop view {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE}".format(
                TARGET_DATABASE=self.target_database.upper(),
                TARGET_SCHEMA=self.target_schema.upper(),
                TABLE=table.upper(),
            )

            self.snowflake.execute(drop_view_sql)

        column_query = (
            "select column_name from {SOURCE_DATABASE}.information_schema.columns "
            "where table_schema='{SOURCE_SCHEMA}' AND table_name = '{TABLE}' and "
            "column_name = '_FIVETRAN_DELETED' ".format(
                SOURCE_DATABASE=self.source_database,
                SOURCE_SCHEMA=self.source_schema,
                TABLE=table.upper(),
            )
        )

        res = self.snowflake.ret_query(column_query)

        if len(res) > 0:
            create_view_sql = (
                "create view if not exists {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE} "
                "as select * "
                "from  {SOURCE_DATABASE}.{SOURCE_SCHEMA}.{TABLE} "
                "where _FIVETRAN_DELETED=FALSE".format(
                    TARGET_DATABASE=self.target_database,
                    TARGET_SCHEMA=self.target_schema,
                    TABLE=table,
                    SOURCE_DATABASE=self.source_database,
                    SOURCE_SCHEMA=self.source_schema,
                )
            )
        else:
            create_view_sql = (
                "create view if not exists {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE} "
                "as select * "
                "from  {SOURCE_DATABASE}.{SOURCE_SCHEMA}.{TABLE}".format(
                    TARGET_DATABASE=self.target_database,
                    TARGET_SCHEMA=self.target_schema,
                    TABLE=table,
                    SOURCE_DATABASE=self.source_database,
                    SOURCE_SCHEMA=self.source_schema,
                )
            )

        self.LOG.info("create view = \n{sql}".format(sql=create_view_sql))
        self.snowflake.execute(create_view_sql)

    def _validate(self, table):

        self.LOG.info("Validating table [{}]".format(table))

        ans = {}

        fivetran_synced_col_exist = True
        created_at_col_exist = True

        column_query = (
            "select column_name from {TARGET_DATABASE}.information_schema.columns "
            "where table_schema='{TARGET_SCHEMA}' AND table_name = '{TABLE}' and "
            "column_name = '_FIVETRAN_SYNCED' ".format(
                TARGET_DATABASE=self.target_database,
                TARGET_SCHEMA=self.target_schema,
                TABLE=table.upper(),
            )
        )

        res = self.snowflake.ret_query(column_query)

        if len(res) == 0:
            fivetran_synced_col_exist = False

        # check if created_at column exists in the prod table.
        check_columns_sql = (
            "SELECT column_name "
            "FROM information_schema.columns  "
            "WHERE table_name='{TABLE_NAME}' and column_name= '{COLUNN_NAME}' ".format(
                TABLE_NAME=table.lower(), COLUNN_NAME="created_at"
            )
        )

        res = self._get_exec_result(check_columns_sql)

        if len(res) == 0:
            created_at_col_exist = False

        if not fivetran_synced_col_exist:
            self.LOG.info("TABLE [{TABLE}] has no _FIVETRAN_SYNCED column".format(TABLE=table))
        elif not created_at_col_exist:
            self.LOG.info('Table [{TABLE}] has no "created_at" timestamp '.format(TABLE=table))
        else:

            max_sync_query = (
                "select max(_FIVETRAN_SYNCED) as max_sync "
                "from {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE}".format(
                    TARGET_DATABASE=self.target_database,
                    TARGET_SCHEMA=self.target_schema,
                    TABLE=table.upper(),
                )
            )

            ret = self.snowflake.ret_query(max_sync_query)

            if ret[0]["MAX_SYNC"] is not None:
                max_sync_time = ret[0]["MAX_SYNC"]
            else:
                max_sync_time = None
                self.LOG.info(
                    "Unable to get the max fivetran synctime for table {table}".format(table=table)
                )

            self.LOG.debug("max_sync_time query = {query}".format(query=max_sync_query))
            self.LOG.info(
                "max_sync_time for {table} is {max_sync_time}".format(
                    table=table, max_sync_time=max_sync_time
                )
            )

            if max_sync_time is not None:
                source_rc_query = (
                    "select count(*) from {table} where created_at < '{timestamp}'".format(
                        table=table, timestamp=max_sync_time
                    )
                )
            else:
                source_rc_query = "select count(*) from {table} ".format(
                    table=table, timestamp=max_sync_time
                )

            res = self._get_exec_result(source_rc_query)
            source_rc = res[0][0]

            self.LOG.info(
                "Source table [{table}] query = {query}".format(table=table, query=source_rc_query)
            )

            # target table row count
            target_rc_query = (
                "select count(*) as rc from {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE}".format(
                    TARGET_DATABASE=self.target_database,
                    TARGET_SCHEMA=self.target_schema,
                    TABLE=table.upper(),
                )
            )

            res = self.snowflake.ret_query(target_rc_query)

            target_rc = res[0]["RC"]
            self.LOG.info(
                "Target table [{table}] query = {query}".format(table=table, query=target_rc_query)
            )
            self.LOG.info(
                "Source : Target => {source_rc} : {target_rc}".format(
                    source_rc=source_rc, target_rc=target_rc
                )
            )

            ans["MAX_SYNC"] = (
                max_sync_time.strftime("%Y-%m-%d %H:%M:%S.%f")
                if max_sync_time is not None
                else "None"
            )
            ans["SOURCE_COUNT"] = source_rc
            ans["TARGET_COUNT"] = target_rc

            if (
                target_rc != source_rc
                and abs(target_rc - source_rc) < 10000
                and target_rc < 10000000
            ):
                self.LOG.info("target count not equal to source count")

                details = {}
                timestamp_query = (
                    "select max(created_at) as MAX_CREATE, max(updated_at) as MAX_UPDATE "
                    "from {SOURCE_DATABASE}.{SOURCE_SCHEMA}.{TABLE} "
                    "where _FIVETRAN_SYNCED <= '{timestamp}'".format(
                        SOURCE_DATABASE=self.source_database,
                        SOURCE_SCHEMA=self.source_schema,
                        timestamp=max_sync_time,
                        TABLE=table.upper(),
                    )
                )

                ret = self.snowflake.ret_query(timestamp_query)

                max_create = ret[0]["MAX_CREATE"]
                max_update = ret[0]["MAX_UPDATE"]

                self.LOG.info(
                    "Max create = {MAX_CREATE}, max update = {MAX_UPDATE}, "
                    "max fivetran_sync = {MAX_SYNC}, diff={diff}".format(
                        MAX_CREATE=max_create,
                        MAX_UPDATE=max_update,
                        MAX_SYNC=max_sync_time,
                        diff=abs(target_rc - source_rc),
                    )
                )

                details["MAX_CREATE"] = max_create.strftime("%Y-%m-%d %H:%M:%S.%f")
                details["MAX_UPDATE"] = max_update.strftime("%Y-%m-%d %H:%M:%S.%f")

                if max_sync_time is not None:
                    source_id_query = (
                        "select id from {table} where created_at < '{timestamp}'".format(
                            table=table, timestamp=max_sync_time
                        )
                    )
                else:
                    "select id from {table} ".format(table=table, timestamp=max_sync_time)

                self.LOG.info("get IDs from prod source: {query}".format(query=source_id_query))

                target_id_query = "select id from {TARGET_DATABASE}.{TARGET_SCHEMA}.{TABLE}".format(
                    TARGET_DATABASE=self.target_database,
                    TARGET_SCHEMA=self.target_schema,
                    TABLE=table.upper(),
                )

                self.LOG.info("get IDs from target: {query}".format(query=target_id_query))

                # get id list from postgres prod
                res = self._get_exec_result(source_id_query)
                source = [x[0] for x in res]
                source_set = set(source)

                # get id list from snowflake flatbook
                res = self.snowflake.ret_query(target_id_query)
                target = [x["ID"] for x in res]
                target_set = set(target)

                diff1 = [x for x in source if x not in target_set]
                diff2 = [x for x in target if x not in source_set]

                if len(diff1) > 0:
                    if len(diff1) > 16384:
                        self.LOG.info("Data in prod flatbook but not in snowflake exceeds 16384.")

                    self.LOG.info(
                        "In prod flatbook but not in snowflake = {list}".format(list=diff1)
                    )
                    # If in source, but not target. This could be because the _fivetran_synced time is
                    # later than the max_sync_time
                    check_diff_sql = (
                        "select id, _FIVETRAN_SYNCED, _FIVETRAN_DELETED, created_at "
                        "from {SOURCE_DATABASE}.{SOURCE_SCHEMA}.{TABLE} "
                        "where id in ({id_list})".format(
                            SOURCE_DATABASE=self.source_database,
                            SOURCE_SCHEMA=self.source_schema,
                            TABLE=table.upper(),
                            id_list=",".join([str(x) for x in diff1[:16384]]),
                        )
                    )

                    df1 = self.snowflake.query_to_df(check_diff_sql)
                    df1["CREATED_AT"] = pd.to_datetime(
                        df1["CREATED_AT"], errors="coerce"
                    ).dt.strftime("%Y-%m-%d %H:%M:%S.%f")
                    df1["_FIVETRAN_SYNCED"] = pd.to_datetime(
                        df1["_FIVETRAN_SYNCED"], errors="coerce"
                    ).dt.strftime("%Y-%m-%d %H:%M:%S.%f")

                    # print the data
                    self.LOG.info("check_diff_sql = {sql}".format(sql=check_diff_sql))
                    self.LOG.info(
                        "In {SOURCE_DATABASE}.{SOURCE_SCHEMA}\n{data}".format(
                            SOURCE_DATABASE=self.source_database,
                            SOURCE_SCHEMA=self.source_schema,
                            data=tabulate(df1, headers="keys", tablefmt="plain"),
                        )
                    )

                    check_diff_prod = (
                        "select id, created_at from {table} where id in ({id_list})".format(
                            table=table, id_list=",".join([str(x) for x in diff1])
                        )
                    )

                    df1_prod = self.Postgres.query_to_df(check_diff_prod)
                    df1_prod["created_at"] = pd.to_datetime(
                        df1_prod["created_at"], errors="coerce"
                    ).dt.strftime("%Y-%m-%d %H:%M:%S.%f")

                    self.LOG.info("check_diff_prod = {sql}".format(sql=check_diff_prod))
                    self.LOG.info(
                        "In Prod table\n{data}".format(
                            data=tabulate(df1_prod, headers="keys", tablefmt="plain")
                        )
                    )

                    details["source_only"] = df1.to_dict()
                    details["prod_only"] = df1_prod.to_dict()

                if len(diff2) > 0:
                    if len(diff2) > 16384:
                        self.LOG.info("Data in target but not in source exceeds 16384.")

                    self.LOG.info("In target but not in source = {list}".format(list=diff2))
                    # If in target, but not source, then check if it's deleted since last sync
                    check_diff_sql = (
                        "select id, _FIVETRAN_SYNCED, _FIVETRAN_DELETED, created_at "
                        "from {SOURCE_DATABASE}.{SOURCE_SCHEMA}.{TABLE} "
                        "where id in ({id_list})".format(
                            SOURCE_DATABASE=self.source_database,
                            SOURCE_SCHEMA=self.source_schema,
                            TABLE=table.upper(),
                            id_list=",".join([str(x) for x in diff2[:16384]]),
                        )
                    )

                    df2 = self.snowflake.query_to_df(check_diff_sql)
                    df2["CREATED_AT"] = pd.to_datetime(
                        df2["CREATED_AT"], errors="coerce"
                    ).dt.strftime("%Y-%m-%d %H:%M:%S.%f")
                    df2["_FIVETRAN_SYNCED"] = pd.to_datetime(
                        df2["_FIVETRAN_SYNCED"], errors="coerce"
                    ).dt.strftime("%Y-%m-%d %H:%M:%S.%f")

                    self.LOG.info("check_diff_sql = {sql}".format(sql=check_diff_sql))
                    self.LOG.info(
                        "In {SOURCE_DATABASE}.{SOURCE_SCHEMA}\n{data}".format(
                            SOURCE_DATABASE=self.source_database,
                            SOURCE_SCHEMA=self.source_schema,
                            data=tabulate(df2, headers="keys", tablefmt="plain"),
                        )
                    )

                    details["target_only"] = df2.to_dict()

                ans["details"] = details

            else:
                self.LOG.info(
                    "Source and Target the same, diff too large to display, or rowcount > 10000000"
                )
                ans["details"] = {}

        return ans

    def sync_table(self, table):

        self._create_view(table)
        res = self._validate(table)

        return (res, table, self.id, self)
