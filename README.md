# deng-jobs

This repo has many independent python and sql jobs owned by the Data Engineering team.

## Project Organization
Below are the important parts of project you need to know to get familiar with this repo:
1. **jobs/**
   - This folder contains the Ally Job specifications
2. **python/**
   - This folder contains python code for Ally jobs
3. **sql/**
   - This folder contains a DBT project defining data models

## Getting Set Up
The `ally-cli`, `dengbase` and `pytest-snowflake` packages are installed from Sonder's
internal (i.e. private) PyPI package repository. 
You will need to set two environment variables for this to work:
```bash
POETRY_HTTP_BASIC_SONDER_USERNAME=<username>
POETRY_HTTP_BASIC_SONDER_PASSWORD=<password>
```
The values of `<username>` and `<password>` are AWS CodeArtifact credentials.
These credentials will be set automatically when running `make init`.

To set up your development environment run:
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

## Contributing

See the [contribution guide](docs/CONTRIB.md) if you are making changes to the repository.

## Ally Jobs
Once you are finished coding and testing your python or sql project, you can schedule your
project on Airflow using Ally. All you need to do is fill create a yml file in **jobs/** folder
and fill in the details related to your job.

### Here is a sample yaml to get you started:
For a comprehensive template with all available configuration options, see [jobs/templates/JOBSPEC_TEMPLATE.yml](jobs/templates/JOBSPEC_TEMPLATE.yml).
```yaml
dag:
  dag_args:
    dag_name: sample_dag_name
    scheduler_interval: '0 * * * *' # Dag runs on this cron schedule
    description: "This is a sample Ally job"
    image: 382627676829.dkr.ecr.us-east-1.amazonaws.com/deng-jobs:{{commit_sha1}} # This shouldn't change for deng-jobs repo
  alerts:
    # priority_level sets the notification priority level for our observability platform: 
    # 'critical' - always notify failure, Correction of Error (COE) follow-up is necessary
    # 'high' - always notify failure, but no COE necessary
    # 'work_hours' - delay notifications generated after 17:30 until 08:00 the next day
    # 'no_alerts' - never generate notifications
    priority_level: critical 
  default_args:
    owner : Data Engineering
    retries: 2    
  tasks: # Think of a dag as a group of tasks which may or may not dependent on each other. We define the tasks below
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
    - SECRET_ENV_1 # If env is a string, we will pull the value from AWS Secrets Manager and pass them to the dag. Work with a member of the Data Engineering team to set up the value in AWS Secrets Manager
    - SECRET_ENV_2
    - CONFIG_ENV: prod # If env is a dict, we pass them as is to the dag
```

Above YAML code translates to below dag in Airflow:

![Image of Ally](https://github.com/Flatbook/deng-jobs/blob/master/img/Ally.png)

### Job Specification Templates

The **jobs/templates/** folder contains comprehensive templates to help you create new jobs:

#### JOBSPEC_TEMPLATE.yml
A complete reference template showing all available Ally configuration options:
- All dag_args, default_args, and alert configuration options
- Task definition examples with resource limits and Jinja templating
- Environment variable and secrets configuration
- Execution order patterns for sequential and parallel tasks
- Built-in validation rules and requirements
- Documentation on using Airflow variables and macros

#### README Templates
- ingestion_pipeline.README.md -> A structured template for documenting data ingestion pipelines:

## dbt/SQL style and coding conventions

The best-practices guide for `dbt` and SQL can be found on the wiki:
https://sonder.help/en/Engineering/Data/Documentation/SqlDbtGuide

## YAML style guide

* Indents should be two spaces
* List items should be indented
* Use a new line to separate list items that are dictionaries where appropriate
* Lines of YAML should be no longer than 80 characters
  * Use multi-line strings when appropriate (see https://yaml-multiline.info/)

**Recommended Editor Extension**: Install the YAML extension from Red Hat for automatic formatting and validation.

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

**Recommended Editor Extension**: Install the Better Jinja extension from samuelcolvin for syntax highlighting and formatting.

### Using Airflow Variables and Macros in Job Specs

Ally job specifications support Jinja templating with three types of template variables:

1. **Environment variables** (from env file):
   ```yaml
   command: python script.py --environment={{ env.config_env }}
   ```

2. **Airflow built-in variables**:
   ```yaml
   command: python script.py --date='{{ ds }}' --end='{{ data_interval_end }}'
   ```
   Common variables: `{{ ds }}` (execution date as YYYY-MM-DD), `{{ data_interval_end }}`, `{{ dag_run }}`

3. **Airflow macros** (requires `{% raw %}` tags):
   ```yaml
   command: python script.py --start='{% raw %}{{ macros.ds_add(ds, -7) }}{% endraw %}' --end='{{ ds }}'
   ```
   This example calculates a date 7 days before the execution date.

For a complete list of available Airflow variables and macros, see:
https://airflow.apache.org/docs/apache-airflow/1.10.9/macros.html

For detailed examples, refer to [jobs/templates/JOBSPEC_TEMPLATE.yml](jobs/templates/JOBSPEC_TEMPLATE.yml).

## Dependency Management
This project uses `Dependabot` to manage dependencies and keep them up-to-date. 
`Dependabot` is configured to check for updates daily and will first try to resolve dependencies
using the public `PyPI` registry then it will check the private `AWS CodeArtifact` registry.

To access the private registry, Dependabot authenticates using a token stored in the `CODE_ARTIFACT_TOKEN` GitHub secret.
This token is automatically refreshed, ensuring uninterrupted access to the private registry. [Here is the repo for dependabot-secret-updater](https://github.com/Flatbook/dependabot-secret-updater)

The `Dependabot` configuration is defined in the `.github/dependabot.yml` file. 

For more details about `Dependabot`, check the [official documentation](https://docs.github.com/en/code-security/dependabot/dependabot-version-updates/configuration-options-for-the-dependabot.yml-file#assignees).
