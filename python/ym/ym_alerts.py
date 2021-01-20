import os
import traceback
from dengbase.sonder_snowflake import SonderSnowflake

from .alerts import (
    BP1_Alert,
    BP2_Alert,
    BP3_Alert,
    FYI1_Alert,
    FYI2_Alert,
    OU1_Alert,
    OU3_Alert,
    OU4_Alert,
    OU5_Alert,
    OU6_Alert,
    alert_check,
    city_obj,
)

rmp_db = str(os.getenv("RMP_DB")).upper()
DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="DATA",
    database=rmp_db,
    schema="RM_PLATFORM",
)
# 1.5 Download city information into city object
cities_dict = city_obj.read_specifications()

# MODIFY THIS LIST FOR NEW ALERTS.
# The function object is not called until the main loop.
package_funcs = {
    "BP1": BP1_Alert.BP1_package,
    "BP2": BP2_Alert.BP2_package,
    "BP3": BP3_Alert.BP3_package,
    "OU1": OU1_Alert.OU1_package,
    "OU3": OU3_Alert.OU3_package,
    "OU4": OU4_Alert.OU4_package,
    "OU5": OU5_Alert.OU5_package,
    "OU6": OU6_Alert.OU6_package,
    "FYI1": FYI1_Alert.FYI1_package,
    "FYI2": FYI2_Alert.FYI2_package,
}


if __name__ == "__main__":
    """Alerts workflow:
    1) Open necessary connections (above)
    2) Download city information, store in object (above)
    3) For each city in YM_ALERTS_CITIES:
    4) For each alert type:
    5) Run analysis according to city parameters
    6) Upload any triggered to the master table
    """
    for city in cities_dict.keys():
        try:
            if cities_dict[city].ym_assigned == "SONDER":
                continue
            print("Analyzing ", city)
            for alert in package_funcs.keys():
                print("Executing function package", alert)
                package_funcs[alert](cities_dict[city])
        except KeyboardInterrupt:
            print("!!!!  Exiting", city, " (keyboard interrupt)  !!!")
            break
        except AssertionError:
            print("!!!!  Exiting", city, " due to city function exception  !!!")
            continue
            # break
        except SystemExit:
            break
        except:
            print("Exception triggered")
            traceback.print_exc()
            # break
            continue

alert_check.alert_check()
print("All Done ;-) ...for now... \n")
