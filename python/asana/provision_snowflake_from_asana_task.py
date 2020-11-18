from dengbase.asana_base import AsanaBase
from datetime import date, datetime
from six import print_
from dengbase.logger import logger
import json
from dateutil.relativedelta import relativedelta
from dengbase.sonder_snowflake import SonderSnowflake
import os

CUSTOM_FIELD_NAME_TO_ID = {
    'sonder-gmail': 1134349199788709,
    'firstname': 1134349199788712,
    'lastname': 1134349199788715,
    'default-role': 1134349199788719,
    'team': 1134349199788739
}

DEFAULT_ROLE_VAL='BUSINESS_OPS' #Assign this default role if defaultrole is missing in Asana request

DATA_ENG_USERS = ['prabal.tiwaree@sonder.com']  # Add more people later
DATA_ENG_USER_FULLNAMES = [
    'Alexander Chen', 'Patrick Lazarus ', 'christian tan', 'joe zhou',  'binay jena' , 'dipti bijpuria', 'mamta gupta', 'pratiksha sathe '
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
asana_comment=''

for t in tasks:
    #to skip information/Template task
    if t['name'] =='Add new tasks in this section' or t['name'].startswith('[Template]'):
        continue

    print_(
        json.dumps(t, indent=4)
    )  #Each task t is a dictionary with default fields returned to be: id, gid, name, resource_type
    """Get custom fields"""
    if 'snowflake access request' in t['name'].lower():
        try:
            custom_fields = asana_obj.get_task_custom_fields(
                t['gid'], custom_field_ids=CUSTOM_FIELD_NAME_TO_ID.values())
            custom_field_to_value = AsanaBase.parse_custom_field_to_value(
                custom_fields)
            #TODO:Make sure custom_field_to_value has all fields and values populated otherwise we could insert nulls
            logger.info(f'Custom field to value: {custom_field_to_value}')
        except Exception as e:
            asana_comment='Error parsing custom fields! Skipping this task.Please add information in required fields as mentioned in the template'
            logger.error(asana_comment)
            logger.error(e)
            asana_obj.client.tasks.add_comment(
                t['gid'],
                params={
                    'text':asana_comment
                })
            continue
        """
            Parse "approved" from tasks comment from one of the DEng members
            TODO: This could be automated down the line so we approve tasks automatically based on certain checks. For now, keep it human.
        """
        logger.info(f'Parsing task stories!')
        stories = asana_obj.client.tasks.stories(t['gid'])
        success = False   #by default success would be false to avoid completion of task without actually granting the role
        asana_comment=''
        task_approved=False
        for story in stories:
            if story["resource_subtype"] == 'comment_added' and story[
                    'type'] == 'comment':
                if story['created_by']['name'].lower(
                ) in DATA_ENG_USER_FULLNAMES and story['text'].lower().strip(
                ) == 'approved':  #FIXME: This could be exploited as users can change their name to whatever they want and comment Approved
                    print_(json.dumps(story, indent=4))
                    logger.info(
                        'The request is approved by DEng users so creating snowflake account'
                    )
                    task_approved=True
                    try:
                        # Instead of creating users, grants users the appropriate roles.
                        # success = snowflake_obj.create_snowflake_account(
                        #     custom_field_to_value['firstname'],
                        #     custom_field_to_value['lastname'],
                        #     custom_field_to_value['sonder-gmail'],
                        #     custom_field_to_value['default-role'])
                        snowflake_obj.grant_snowflake_privileges(custom_field_to_value['sonder-gmail'].upper(),
                                                                           custom_field_to_value['default-role'] or DEFAULT_ROLE_VAL,True)
                        asana_comment=f"{custom_field_to_value['default-role'] or DEFAULT_ROLE_VAL} has been granted to this user! Please use Snowflake app in Okta to login!"
                        success = True
                        
                    except Exception as e:
                        asana_comment=f"Unable to grant role {custom_field_to_value['default-role'] or DEFAULT_ROLE_VAL} to this user. Kindly ensure mandatory field sonder-gmail address is filled correctly and Snowflake app is added in Okta for this user"
                        logger.error(
                            f"Unable to grant role {custom_field_to_value['default-role']} for this user!: {str(e)}"
                        )
                        success = False
                        break          
        if success:
            logger.info('Completing the task')
            asana_obj.client.tasks.add_comment(
                t['gid'],
                params={
                    'text':asana_comment
                })
            asana_obj.client.tasks.update(t['gid'], params={'completed': True})
        elif task_approved==False:
            logger.info('Skipping this user as the task is still not approved')
            asana_comment='waiting for approval from DEng'
            asana_obj.client.tasks.add_comment(
                t['gid'],
                params={
                    'text':asana_comment
                })
            continue 
        else:
            asana_obj.client.tasks.add_comment(
                t['gid'],
                params={
                    'text':asana_comment
                })
    else:
        asana_comment=f'Task name should only say "snowflake access request"! Skipping this user!'
        logger.error(
            f'Task name should say "snowflake access request"! Skipping this user!'
        )
        asana_obj.client.tasks.add_comment(
                t['gid'],
                params={
                    'text':asana_comment
                })
# - End snowflake connection by calling the destroyer
snowflake_obj.close()
