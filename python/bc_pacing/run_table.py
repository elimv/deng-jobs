import numpy as np
import os
import pandas as pd
import sys
import traceback
from dengbase.sonder_snowflake import SonderSnowflake

from python.bc_pacing.bchs_pacing import package

dwh_hook = SonderSnowflake(
    database="dwh", user=os.getenv("SNOWFLAKE_USER"), password=os.getenv("SNOWFLAKE_PASSWORD")
)

rm_platform_hook = SonderSnowflake(
    database="rm_platform",
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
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
