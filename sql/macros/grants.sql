{% macro on_run_end_grant_privileges(target_schema) %}
    {% if  'anaplan' in target_schema.lower() %}
         grant usage on schema {{ target_schema }} to role readonly_privileged;
         grant select on all tables in schema {{ target_schema }} to role readonly_privileged;
         grant select on all views in schema {{ target_schema }} to role readonly_privileged;
    {% else %}
         grant usage on schema {{ target_schema }} to role readonly_general;
         grant all privileges on schema {{ target_schema }} to role data;
         grant usage on schema {{ target_schema }} to prod_readonly;
         grant usage on schema {{ target_schema }} to metabase_readonly;
         grant all privileges on schema {{ target_schema }}  to dwh_writeread;
         grant all privileges on schema {{ target_schema }}  to prod_writeread;
         grant select on all tables in schema {{ target_schema }} to role prod_readonly;
         grant select on all tables in schema {{ target_schema }} to role metabase_readonly;
         grant all on all tables in schema {{ target_schema }} to role dwh_writeread;
         grant all on all tables in schema {{ target_schema }} to role prod_writeread;
         grant select on all views in schema {{ target_schema }} to role prod_readonly;
         grant select on all views in schema {{ target_schema }} to role metabase_readonly;
         grant select on all tables in schema {{ target_schema }} to role readonly_general;
         grant select on all views in schema {{ target_schema }} to role readonly_general;
    {% endif %}

{% endmacro %}