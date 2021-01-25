import numpy as np
import os
import pandas as pd
import sys
import traceback
from dengbase.sonder_snowflake import SonderSnowflake

from python.bc_pacing.bchs_pacing import package
from python.snowflake_default_config import get_snowflake_default_config

snowflake_default_config = get_snowflake_default_config()

dwh_hook = SonderSnowflake(
    database="dwh",
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    account=snowflake_default_config.account,
    schema=snowflake_default_config.schema,
    role=snowflake_default_config.role,
    warehouse=snowflake_default_config.warehouse,
)

rm_platform_hook = SonderSnowflake(
    database="rm_platform",
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    account=snowflake_default_config.account,
    schema=snowflake_default_config.schema,
    role=snowflake_default_config.role,
    warehouse=snowflake_default_config.warehouse,
)

package_funcs = {
    "BC_pacing": package,
}


def main():
    for row in package_funcs.keys():
        try:
            print("Executing function package", row)
            package_funcs[row](dwh_hook, rm_platform_hook)

        except (KeyboardInterrupt):
            print("!!!!  Exiting", " (keyboard interrupt)  !!!")
            break
        except (AssertionError):
            print("!!!!  Exiting", " due to function exception  !!!")
            continue
        except (SystemExit):
            break
        except:
            print("Exception triggered")
            traceback.print_exc()
            continue


if __name__ == "__main__":
    main()
