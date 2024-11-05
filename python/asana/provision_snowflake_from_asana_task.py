import json
import os
from datetime import date
from dateutil.relativedelta import relativedelta
from dengbase.asana_base import AsanaBase
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from operator import itemgetter
from six import print_
from typing import Optional

CUSTOM_FIELD_NAME_TO_ID = {
    "sonder-gmail": 1134349199788709,
    "firstname": 1134349199788712,
    "lastname": 1134349199788715,
    "default-role": 1134349199788719,
    "team": 1134349199788739,
}

DEFAULT_ROLE_VAL = (
    "BUSINESS_OPS"  # Assign this default role if defaultrole is missing in Asana request
)

DATA_ENG_USER_FULLNAMES = [
    "patrick lazarus",
    "vitaly galchenko",
    "joe zhou",
    "abhinav aggarwal",
    "pratiksha sathe",
    "niti goel",
    "eliseo moreno",
]


def get_most_recent_comment_by_user_for_task(task_gid: str, user_gid: str) -> Optional[str]:
    task_comments = list(
        story
        for story in asana_obj.client.stories.get_stories_for_task(task_gid)
        if story["type"] == "comment"
    )
    task_comments_by_user = [
        comment for comment in task_comments if comment["created_by"]["gid"] == user_gid
    ]

    if not len(task_comments_by_user):
        # No matching comments
        return None

    # The `created_at` field is a string formatted like '2024-10-17T13:21:16.629Z'
    # Conveniently these sort as you would expect to sort date times
    most_recent_comment_by_bot = max(task_comments_by_user, key=itemgetter("created_at"))

    return most_recent_comment_by_bot["text"]


def add_comment_to_task_without_repeating(
    task_gid: str, comment: str, most_recent_comment: Optional[str]
) -> None:
    if most_recent_comment is not None and comment == most_recent_comment:
        # Comment is the same as previous, so do nothing
        logger.info("Skip commenting (most recent comment's text is same as text to post)")
        return
    asana_obj.client.tasks.add_comment(task_gid, params={"text": asana_comment})


# - Initialize asana and snowflake objects
asana_obj = AsanaBase(access_token_env=os.environ["ASANA_PAT"], workspace="sonder.com")

response = asana_obj.client.users.get_user("me")
asana_bot_user_gid = response["gid"]

snowflake_obj = SonderSnowflake(
    user=os.environ["AIRFLOW_SNOWFLAKE_ACCTADMIN_USER"],
    password=os.environ["AIRFLOW_SNOWFLAKE_ACCTADMIN_PW"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="ACCOUNTADMIN",
    database="dwh",
    schema="airdna",
)  # TODO: need to fill in priv_key_info
tasks = asana_obj.get_tasks_by_project(
    project_name="Snowflake Access Requests", completed_since=date.today() + relativedelta(days=+1)
)
logger.info("Retrieving tasks!")
# For each of the task returned, do the following:
#     - Check to make sure task name has Snowflake Access Request
#     - Pull custom fields if above is true
#     - Add DEng team members as followers to the task
#     - Make sure the task comment has "approved" from one of the DEng members
#     - If above is true, then create a snowflake account for the member
#     - Add a comment saying "snowflake account has created ... "
#     - Complete the task
custom_field_to_value = {}
asana_comment = ""


for t in tasks:
    # to skip information/Template task
    if t["name"] == "Add new tasks in this section" or t["name"].startswith("[Template]"):
        continue

    # Each task t is a dictionary with default fields returned to be: id, gid, name, resource_type
    print(json.dumps(t, indent=4))

    most_recent_comment = get_most_recent_comment_by_user_for_task(t["gid"], asana_bot_user_gid)

    # Get custom fields
    if "snowflake access request" in t["name"].lower():
        try:
            custom_fields = asana_obj.get_task_custom_fields(
                t["gid"], custom_field_ids=CUSTOM_FIELD_NAME_TO_ID.values()
            )
            custom_field_to_value = AsanaBase.parse_custom_field_to_value(custom_fields)
            # TODO: Make sure custom_field_to_value has all fields and values populated
            #       otherwise we could insert nulls
            logger.info(f"Custom field to value: {custom_field_to_value}")
        except Exception as e:
            asana_comment = (
                "Error parsing custom fields! Skipping this task. "
                "Please add information in required fields as mentioned in the template"
            )
            logger.error(asana_comment)
            logger.error(e)
            add_comment_to_task_without_repeating(t["gid"], asana_comment, most_recent_comment)
            continue

        # Parse "approved" from tasks comment from one of the DEng members
        # TODO: This could be automated down the line so we approve tasks automatically based
        #       on certain checks. For now, keep it human.
        logger.info("Parsing task stories!")
        stories = asana_obj.client.tasks.stories(t["gid"])

        # By default success would be false to avoid completion of task without
        # actually granting the role
        success = False
        asana_comment = ""
        task_approved = False
        for story in stories:
            if (
                story["resource_subtype"] == "comment_added"
                and story["created_by"]["name"].lower() in DATA_ENG_USER_FULLNAMES
                and story.get("text", "").lower().strip() == "approved"
            ):
                # FIXME: This could be exploited as users can change their name to whatever
                #        they want and comment Approved
                print_(json.dumps(story, indent=4))
                logger.info("The request is approved by DEng users so creating snowflake account")
                task_approved = True
                role = custom_field_to_value["default-role"] or DEFAULT_ROLE_VAL
                try:

                    snowflake_obj.grant_snowflake_privileges(
                        custom_field_to_value["sonder-gmail"].upper().strip(),
                        custom_field_to_value["default-role"] or DEFAULT_ROLE_VAL,
                        True,
                    )
                    asana_comment = (
                        f"{role} has been granted to this user! "
                        f"Please use Snowflake app in Okta to login!"
                    )
                    success = True

                except Exception as exc:
                    asana_comment = (
                        f"Unable to grant role {role} to this user. "
                        f"Kindly ensure mandatory field sonder-gmail address is "
                        f"filled correctly and Snowflake app is added in Okta for this user"
                    )
                    logger.error(
                        f"Unable to grant role {custom_field_to_value['default-role']} "
                        f"for this user!: {str(exc)}"
                    )
                    success = False
                    break
        if success:
            logger.info("Completing the task")
            add_comment_to_task_without_repeating(t["gid"], asana_comment, most_recent_comment)
            asana_obj.client.tasks.update(t["gid"], params={"completed": True})
        elif not task_approved:
            logger.info("Skipping this user as the task is still not approved")
            asana_comment = "waiting for approval from DEng"
            add_comment_to_task_without_repeating(t["gid"], asana_comment, most_recent_comment)
            continue
        else:
            add_comment_to_task_without_repeating(t["gid"], asana_comment, most_recent_comment)
    else:
        asana_comment = 'Task name should only say "snowflake access request"! Skipping this user!'
        logger.error('Task name should say "snowflake access request"! Skipping this user!')
        add_comment_to_task_without_repeating(t["gid"], asana_comment, most_recent_comment)
# - End snowflake connection by calling the destroyer
snowflake_obj.close()
