# load_tableau_metadata

## Description
This job is used to weekly load the metadata provided by tableau into snowflake. It is only loading the customsql metadata but this framework can be used to load other information made available by tableau using the metadata api.
Customsql is sql embedded in tableau workbook and used to power the workbook. Adding customsql metadata in snowflake will enable us to get the downstream impact in the tableau of our cdms and other data models.
Tableau metadata api: https://help.tableau.com/current/api/metadata_api/en-us/index.html
Personal access token required for authentication is stored in 
    Account: sonder-data (078794231609)
    Name: `prod/ally/tableau_access_token`
Personal access token can be created by following the steps mentioned in the link.
https://help.tableau.com/current/pro/desktop/en-us/useracct.htm#create-a-personal-access-token

## Source
Tableau server
https://help.tableau.com/current/api/metadata_api/en-us/reference/customsqltable.doc.html


## Target
The data is loaded in `PROD_REPL.TABLEAUDB.CUSTOMSQL_METADATA`


## Idempotency
In the event of failure, this job can be re-run safely.
If the failure is due to the personal access token being expired, anyone with site admin privileges can create their personal access token and update the secret in the secrets manager.