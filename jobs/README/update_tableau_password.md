# update_tableau_password

## Description
This job is used to update the passwords for the snowflake users listed in environment variable `SNOWFLAKE_USER_FOR_TABLEAU`. There are curretly 3 Snowflake users for tableau. These user credentials are embedded in the datasources allowing tableau to refresh data in background. 
1.  FPA_TABLEAU_CREATOR
2.  TABLEAU_CREATOR
3.  WORKDAY_READONLY_TABLEAU_CREATOR
List of snowflake users can be set in the envrionment variable as part of a string as follows.
'TABLEAU_CREATOR, FPA_TABLEAU_CREATOR, WORKDAY_READONLY_TABLEAU_CREATOR'
This will allow us to choose which user we want to update passwords for in tableau.
Passwords for the users needs to be first updated in snowflake and then in secrets manager.
This job updates passwords for both embedded datasources and published datasources.

NOTE: Format for storing tableau credentials in secrets manager is as follows-
prod/tableau/<snowflake_username>

Tableau uses personal access token for authentication.

Steps to update the tableau authentication token:
1. Create personal access token by following the steps mentioned in the link below.
    https://help.tableau.com/current/pro/desktop/en-us/useracct.htm#create-a-personal-access-token
2. Copy the token name and the token value as it will be shown once during creation of the token.
3. Update the token value and name in secrets manager in the following aws account and name.
    Account: sonder-data (078794231609)
    Name: `prod/ally/tableau_access_token`

## Source
Tableau server client
https://tableau.github.io/server-client-python/docs/


## Target
None


## Idempotency
In the event of failure, this job can be re-run safely.
If the failure is due to the personal access token being expired, anyone with Tableau site admin privileges can create a new access token and update the secret in the secrets manager (see the process above).

## SLA
None