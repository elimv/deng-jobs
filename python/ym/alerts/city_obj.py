import os
from dengbase.sonder_snowflake import SonderSnowflake

rmp_db = str(os.getenv('RMP_DB')).lower()
CITY_SQL = "select * from {}.rm_platform.ym_alerts_cities order by city_name"
DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database=rmp_db,
                      schema='rm_platform')


def read_specifications():
    city_query = CITY_SQL.format(rmp_db.format(rmp_db))
    cities_df = DWH.query_to_df(city_query)
    cities_df.columns = cities_df.columns.str.lower()
    # print('I read these cities first... \n', cities_df.head())
    cities_df.set_index('city_name', drop=True, inplace=True, verify_integrity=True)
    # print('I read these cities \n', cities_df.head())
    cities_dict = cities_df.to_dict('index')
    city_obj_dict = {}
    for ckey in cities_dict.keys():
      city_obj_dict[ckey] = City(ckey, cities_dict[ckey])
    # print('Now here.... ')
    print(city_obj_dict)
    return city_obj_dict


class City:
    def __init__(self, city, attr_dict):
        ''' Initialize using attr_dict, a dict from sql_query of
        YM_ALERTS_CITIES, which should contain a particular city's attributes '''
        self.city_name = city
        for k, v in attr_dict.items():
            setattr(self, k, v)

    def __str__(self):
        return self.name + '_obj'

# read_specifications()
