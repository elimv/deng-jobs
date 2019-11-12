from asana_base import AsanaBase
from datetime import date, datetime
from six import print_
from logger import logger
import json
#from snowflake_connector import Snowflake
from dateutil.relativedelta import relativedelta
from sonder_snowflake import SonderSnowflake
import os

CUSTOM_FIELD_NAME_TO_ID = {
    'sonder-gmail': 1134349199788709,
    'firstname': 1134349199788712,
    'lastname': 1134349199788715,
    'default-role': 1134349199788719,
    'team': 1134349199788739
}

DATA_ENG_USERS = ['prabal.tiwaree@sonder.com']  # Add more people later
DATA_ENG_USER_FULLNAMES = [
    'prabal tiwaree', 'santosh nagaral', 'christian tan', 'joe zhou'
]

# - Initialize asana and snowflake objects
asana_obj = AsanaBase(access_token_env=os.environ['ASANA_PAT'],
                      workspace='sonder.com')
#snowflake_obj = Snowflake(SF_USERNAME, SF_ACCOUNT)
snowflake_obj = SonderSnowflake(
    user=os.environ['AIRFLOW_SNOWFLAKE_ACCTADMIN_USER'],
    password=os.environ['AIRFLOW_SNOWFLAKE_ACCTADMIN_PW'],
    warehouse='data_etl',
    account='yq44389.us-east-1',
    role='ACCOUNTADMIN',
    database='dwh',
    schema='airdna')  # TODO: need to fill in priv_key_info
'''[completed_since] : {String} Only return tasks that are either incomplete or that have been completed since this time.'''
tasks = asana_obj.get_tasks_by_project(
    project_name='Snowflake Access Requests',
    completed_since=date.today() + relativedelta(days=+1))
logger.info('Retrieving tasks!')
"""
For each of the task returned, do the following:
    - Check to make sure task name has Snowflake Access Request
    - Pull custom fields if above is true
    - Add DEng team members as followers to the task
    - Make sure the task comment has "approved" from one of the DEng members
    - If above is true, then create a snowflake account for the member
    - Add a comment saying "snowflake account has created ... "
    - Complete the task
"""
custom_field_to_value = {}
for t in tasks:
    print_(
        json.dumps(t, indent=4)
    )  #Each task t is a dictionary with default fields returned to be: id, gid, name, resource_type
    """Get custom fields"""
    if 'snowflake access request' in t['name'].lower():
        try:
            custom_fields = asana_obj.get_task_custom_fields(
                t['gid'], custom_field_ids=CUSTOM_FIELD_NAME_TO_ID.values())
            if custom_fields is None:
                continue
            custom_field_to_value = AsanaBase.parse_custom_field_to_value(
                custom_fields)
            #TODO:Make sure custom_field_to_value has all fields and values populated otherwise we could insert nulls
            logger.info(f'Custom field to value: {custom_field_to_value}')
            """Add DEng team members as followers"""
            logger.info(
                f"Adding following Data Engineering members as task followers! {DATA_ENG_USERS}"
            )
            asana_obj.client.tasks.add_followers(
                t['gid'], params={'followers': DATA_ENG_USERS})
        except:
            logger.error(f'Error parsing custom fields! Skipping this task')
            continue
        """
            Parse "approved" from tasks comment from one of the DEng members
            TODO: This could be automated down the line so we approve tasks automatically based on certain checks. For now, keep it human.
        """
        logger.info(f'Parsing task stories!')
        stories = asana_obj.client.tasks.stories(t['gid'])
        success = False
        for story in stories:
            if story["resource_subtype"] == 'comment_added' and story[
                    'type'] == 'comment':
                if story['created_by']['name'].lower(
                ) in DATA_ENG_USER_FULLNAMES and story['text'].lower(
                ) == 'approved':  #FIXME: This could be exploited as users can change their name to whatever they want and comment Approved
                    print_(json.dumps(story, indent=4))
                    logger.info(
                        'The request is approved by DEng users so creating snowflake account'
                    )
                    try:
                        success = snowflake_obj.create_snowflake_account(
                            custom_field_to_value['firstname'],
                            custom_field_to_value['lastname'],
                            custom_field_to_value['sonder-gmail'],
                            custom_field_to_value['default-role'])
                        break
                    except Exception as e:
                        logger.error(
                            f'Unable to create snowflake account for this user!'
                        )
                        raise e
                        break
        if success:
            logger.info('Completing the task')
            asana_obj.client.tasks.add_comment(
                t['gid'],
                params={
                    'text':
                    f'Snowflake account has been created! Please use https://yq44389.us-east-1.snowflakecomputing.com and your sonder gmail to login!'
                })
            asana_obj.client.tasks.update(t['gid'], params={'completed': True})
        else:
            logger.error(
                f'Could not create snowflake account for user: {custom_field_to_value["sonder-gmail"]}!'
            )
    else:
        logger.error(
            f'Task name should say "snowflake access request"! Skipping this user!'
        )
# - End snowflake connection by calling the destroyer
snowflake_obj.close()
