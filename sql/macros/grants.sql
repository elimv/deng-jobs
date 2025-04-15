{% macro on_run_end_grant_privileges(target_schema) %}
    {% if  target_schema.lower() == 'anaplan' %}
        {% for schema in schemas %}
             grant usage on schema {{ schema }} to role readonly_privileged;
             grant select on all tables in schema {{ schema }} to role readonly_privileged;
             grant select on all views in schema {{ schema }} to role readonly_privileged;
        {% endfor %}
    {% elif target_schema.lower() == 'backbone_public' %}
        {{ log("Setting grants for backbone_public", info=True) }}
        grant usage, create view on schema {{ target_schema }} to role data;
        {% for role_name in ['readonly_general', 'prod_readonly', 'metabase_readonly', 'dwh_writeread', 'prod_writeread'] %}
            grant usage on schema {{ target_schema }} to role {{ role_name }};
            grant select on all tables in schema {{ target_schema }} to role {{ role_name }};
            grant select on all views in schema {{ target_schema }} to role {{ role_name }};
        {% endfor %}
    {% elif target_schema.lower() == 'google_sheets' %}
        {{ log("Setting grants for google_sheets", info=True) }}
        grant usage on schema {{ target_schema }} to role data;
        {% for role_name in ['readonly_general', 'prod_readonly', 'metabase_readonly', 'dwh_writeread', 'prod_writeread'] %}
            grant usage on schema {{ target_schema }} to role {{ role_name }};
            grant select on all tables in schema {{ target_schema }} to role {{ role_name }};
            grant select on all views in schema {{ target_schema }} to role {{ role_name }};
        {% endfor %}
    {% elif target_schema.lower() == 'airdna' %}
        {{ log("Skip setting grants for airdna", info=True) }}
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
