# deng-jobs

## Overview
This repo has all the python and sql jobs owned by the Data Engineering team.

You'll need to have your AWS key env variables set up for the server to connect to redshift.

## Project Organization
Below are the important parts of project you need to know to get familiar with this repo:
1. **jobs/**
   - This folder consists of the Ally Job description.
2. **python/**
   - This folder contains python projects owned by the Data Eng team
2. **sql/**
   - This folder contains DBT project. DBT project contains multiple sql files.

## Getting Set Up
The `ally-cli`, `dengbase` and `pytest-snowflake` packages are installed from Sonder's internal Artifactory PyPI 
repository. You will need to set two environment variables for this to work:
```bash
POETRY_HTTP_BASIC_SONDER_USERNAME=<username>
POETRY_HTTP_BASIC_SONDER_PASSWORD=<password>
```
poetry `username` and `password` are `ARTIFACTORY` credentials.
### Getting ARTIFACTORY Credentials
1. Install sonder-cli or upgrade sonder-cli to then latest version
Following instructions from https://sonder.help/en/Engineering/infrastructure/docs/howto/sonder-cli/install
2. Run `sonder login` to acquire `artifcatory` credentials
If If it is your first time to run `sonder login`, the command will prompt you to set password to sonder-cli keychain file
store the password in your okta you will need to enter password every time to use the cli)
3. Run `eval $(sonder config)` to set all relevant environment in your current shell
4. You can verify if artifactory credentials have set by running `env | grep ARTIFACTORY_`
5. Finally, you can set POETRY credentials by running:
```bash
export POETRY_HTTP_BASIC_SONDER_USERNAME=$ARTIFACTORY_EMAIL
export POETRY_HTTP_BASIC_SONDER_PASSWORD=$ARTIFACTORY_API_KEY
```

Alternatively the credentials can be found in AWS Secrets Manager.
* Account: sonder-prod-data (078794231609)
* Secret name: `Artifactory/PyPI/credentials`


Install dependencies:
```bash
poetry install --no-dev
```

To run tests you will also need to install development dependencies:
```bash
poetry install
```

To set up pre-commit hooks (for checking type hints, and formatting):
```bash
make init
```
This will install production and development dependencies (if you haven't already done so),
as well as set up `git` pre-commit and pre-push hooks using `pre-commit` (https://pre-commit.com/).
The pre-commit hook will check code formatting (with `black`, `flake8` and `isort`) as well
as type hinting (with `mypy`). The pre-push hook will run tests (with `mypy`).

**Note**, you can do a one-time skip of specific checks with the following:

```bash
SKIP=pytest git push
```

You can also skip multiple checks with:

```bash
SKIP=black,isort git commit
```

You can skip all checking with:

```bash
git commit --no-verify
```

*For running job in local machine through container `Makefile` is handy*
```bash
GITHUB_TOKEN=xxxxxxxx make env-up
```
*This setup provisions AWS through `.env` values authenticated through Okta*

## How to create an Ally Job
Once you are finished coding and testing your python or sql project, you can schedule your
project on Airflow using Ally. All you need to do is fill create a yml file in **jobs/** folder
and fill in the details related to your job.

### Here is a sample yaml to get you started:
```yaml
dag:
  dag_args:
    dag_name: sample_dag_name
    scheduler_interval: '0 * * * *' # Dag runs on this cron schedule
    description: "This is a sample Ally job"
    image: 382627676829.dkr.ecr.us-east-1.amazonaws.com/deng-jobs:latest # This shouldn't change for deng-jobs repo
  default_args:
    owner : Data Engineering
    retries: 2
    page_on_failure: True # Default is False. If True, you will receive a page on below pager_address when the job fails.*
    pager_address: pagerduty-DataEngineering-Datadog # This pager address will get paged when job fails
    email_on_failure: True # Default is False. This is send emails to below defined email list when the job fails**
    email: #  Below two email address will get paged when job fails
      - your_email@sonder.com
      - another_email@sonder.com
  tasks: # Think of a dag as a group of tasks which may or may not dependant on each other. We define the tasks below
    - task_name: sample_task1
      command: '/bin/bash -c "cd python/your_python_project && python your_python_program.py"'
    - task_name: sample_task2
      command: '/bin/bash -c "cd python/your_python_project && python your_python_program.py"'
    - task_name: sample_task3
      command: '/bin/bash -c "cd python/your_python_project && python your_python_program.py"'
  execution_order: # Below defines the tasks execution order. Refer https://airflow.apache.org/docs/stable/tutorial.html#setting-up-dependencies for more info
    - sample_task1 >> sample_task2 # This means sample_task2 depends on sample_task1
    - sample_task1 >> sample_task3 # This means sample_task3 depends on sample_task1
  env: # ENV variables in Ally can be a key value pair or a string
    - SECRET_ENV_1 # If env is a string, we will pull the value from AWS Secrets Manager and pass them to the dag . Work with someone of the deng team to setup the value in AWS Secrets Manager
    - SECRET_ENV_2
    - CONFIG_ENV: prod # If env is a dict, we pass them as is to the dag
```

Above YAML code translates to below dag in Airflow:

![Image of Ally](https://github.com/Flatbook/deng-jobs/blob/master/img/Ally.png)

### Testing your job locally


# dbt coding conventions

## Model configuration

- Model-specific attributes (like sort/dist keys) should be specified in the model.
- If a particular configuration applies to all models in a directory, it should be specified in the `dbt_project.yml` file.
- In-model configurations should be specified like this:

```python
{{
  config(
    materialized = 'table',
    sort = 'id',
    dist = 'id'
  )
}}
```


## dbt conventions
* Only `stg_` models (or `base_` models if your project requires them) should select from `source`s.
* All other models should only select from other models.

## Testing

- Every subdirectory should contain a `schema.yml` file, in which each model in the subdirectory is tested.
- At a minimum, unique and not_null tests should be applied to the primary key of each model.

## Naming and field conventions

* Schema, table and column names should be in `snake_case`.
* Use names based on the _business_ terminology, rather than the source terminology.
* Table names should be plurals, e.g. `accounts`.
* Each model should have a primary key.
* The primary key of a model should be named `<object>_id`, e.g. `account_id` – this makes it easier to use `using` for joins (see below).
* Timestamp columns should be named `<event>_at`, e.g. `created_at`, and should be in UTC. If a different timezone is being used, this should be indicated with a suffix, e.g `created_at_pt`.
* Booleans should be prefixed with `is_` or `has_`.
* Price/revenue fields should be in decimal currency (e.g. `19.99` for $19.99; many app databases store prices as integers in cents). If non-decimal currency is used, indicate this with suffix, e.g. `price_in_cents`.
* Avoid reserved words as column names
* Consistency is key! Use the same field names across models where possible, e.g. a key to the `customers` table should be named `customer_id` rather than `user_id`.

## CTEs

- All `{{ ref('...') }}` statements should be placed in CTEs at the top of the file
- Where performance permits, CTEs should perform a single, logical unit of work.
- CTE names should be as verbose as needed to convey what they do
- CTEs with confusing or noteable logic should be commented
- CTEs that are duplicated across models should be pulled out into their own models
- CTEs should be formatted like this:

``` sql
with events as (

    ...

),

-- CTE comments go here
filtered_events as (

    ...

)

select * from filtered_events
```

## SQL style guide

- Indents should be four spaces (except for predicates, which should line up with the `where` keyword)
- Lines of SQL should be no longer than 80 characters
- Field names and function names should all be lowercase
- The `as` keyword should be used when aliasing a field or table
- Fields should be stated before aggregates / window functions
- Ordering and grouping by a number (eg. group by 1, 2) is preferred. Note that if you are grouping by more than a few columns, it may be worth revisiting your model design.
- When possible, take advantage of `using` in joins
- Prefer `union all` to `union` [*](http://docs.aws.amazon.com/redshift/latest/dg/c_example_unionall_query.html)
- Avoid table aliases in join conditions (especially initialisms) – it's harder to understand what the table called "c" is compared to "customers".
- If joining two or more tables, _always_ prefix your column names with the table alias. If only selecting from one table, prefixes are not needed.
- Be explicit about your join (i.e. write `inner join` instead of `join`). `left joins` are normally the most useful, `right joins` often indicate that you should change which table you select `from` and which one you `join` to.

- *DO NOT OPTIMIZE FOR A SMALLER NUMBER OF LINES OF CODE. NEWLINES ARE CHEAP, BRAIN TIME IS EXPENSIVE*

### Example SQL
```sql
with my_data as (

    select * from {{ ref('my_data') }}

),

some_cte as (

    select * from {{ ref('some_cte') }}

),

final as (

    select [distinct]
        my_data.field_1,
        my_data.field_2,
        my_data.field_3,

        -- use line breaks to visually separate calculations into blocks
        case
            when my_data.cancellation_date is null and my_data.expiration_date is not null then expiration_date
            when my_data.cancellation_date is null then my_data.start_date + 7
            else my_data.cancellation_date
        end as cancellation_date,

        -- use a line break before aggregations
        sum(some_cte.field_4),
        max(some_cte.field_5)

    from my_data

    left join some_cte using (id)

    where my_data.field_1 = 'abc'
      and (
          my_data.field_2 = 'def' or
          my_data.field_2 = 'ghi'
      )

    group by 1, 2, 3, 4
    having count(*) > 1

)

select * from final

```

- If you cannot use a `using` clause for a join, your join should list the "left" table first (i.e. the table you are selecting `from`):
```sql
select
    trips.*,
    drivers.rating as driver_rating,
    riders.rating as rider_rating

from trips

left join users as drivers
    on trips.driver_id = drivers.user_id

left join users as riders
    on trips.rider_id = riders.user_id

```

## YAML style guide

* Indents should be two spaces
* List items should be indented
* Use a new line to separate list items that are dictionaries where appropriate
* Lines of YAML should be no longer than 80 characters.

### Example YAML
```yaml
version: 2

models:
  - name: events
    columns:
      - name: event_id
        description: This is a unique identifier for the event
        tests:
          - unique
          - not_null

      - name: event_time
        description: "When the event occurred in UTC (eg. 2018-01-01 12:00:00)"
        tests:
          - not_null

      - name: user_id
        description: The ID of the user who recorded the event
        tests:
          - not_null
          - relationships:
              to: ref('users')
              field: id
```


## Jinja style guide

* When using Jinja delimiters, use spaces on the inside of your delimiter, like `{{ this }}` instead of `{{this}}`
* Use newlines to visually indicate logical blocks of Jinja
