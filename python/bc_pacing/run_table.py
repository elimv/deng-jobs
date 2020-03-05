import os
import sys
import numpy as np
import pandas as pd
import traceback

import sonder_etl as setl


from sonder_snowflake import SonderSnowflake
snow_control = SonderSnowflake(database='prod_repl',
                                schema='flatbook',
                                user=os.getenv('SNOWFLAKE_USER'),
                                password=os.getenv("SNOWFLAKE_PASSWORD"))


#print('Initiating')

#run locally:
# os.chdir('/Users/Sharanya/Documents/Notebooks/BC_Pacing_Metric')

### 1) Establish Connections (choose appropriate env)
snow_control= setl.snow_controller.get_snow_controller(
    'rm_platform_etl', 
    #environment='development'
    #environment='staging'
    environment='production'
    )
snow_control.get_engine()

 
#### The function object is not called until the main loop.
package_funcs = {
  'BC_pacing' : bchs_pacing.package,
  }

if __name__ == '__main__':
  ''' Alerts workflow:
  1) Open necessary connections (above)
  2) Download city information, store in object (above)
  3) For each city in YM_ALERTS_CITIES:
    4) For each alert type:
      5) Run analysis according to city parameters
      6) Upload any triggered to the master table
  '''

for row in package_funcs.keys():
    try:
        print('Executing function package', row)
        package_funcs[row]( 
          snow_control.engine
          )

    except (KeyboardInterrupt):
        print('!!!!  Exiting', ' (keyboard interrupt)  !!!')
        break
    except (AssertionError):
        print('!!!!  Exiting',' due to function exception  !!!')
        continue
        #break
    except (SystemExit):
        break
    except:
        print('Exception triggered')
        traceback.print_exc()
        #break
        continue

print('Closing Snowflake connection')
snow_control.connection.close()
snow_control.engine.dispose()
