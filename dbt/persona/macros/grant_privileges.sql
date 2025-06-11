{% macro grant_privileges(results) -%}

{# This macro loops through individual nodes to grant permissions to projects reader role #}
{# We also grant USAGE permission on the #}
{# database and schemas so that the roles can actually see the data model tables/views #}

    {% set database_permissions = [] -%}
    {% set schema_permissions = [] -%}
    {% set project_reader_role = target.database ~ "_" ~ target.schema ~ "_reader_non_sensitive_role" -%}
    {% for res in results if res.node.resource_type in ["model","snapshot"] and res.node.config.materialized in ["view","table","snapshot","dynamic_table","incremental"] -%}
        {% set grant_sql -%}
            {% set materialized = "view" if res.node.config.materialized == "view" else "table" -%}
            grant select on {{ materialized }} {{ res.node.database }}.{{ res.node.schema }}.{{ res.node.alias }} to role {{ project_reader_role }};
            {% if [res.node.database,project_reader_role] not in database_permissions -%}
                grant usage on database {{ res.node.database }} to role {{ project_reader_role }};
                {% do database_permissions.append([res.node.database,role]) -%}
            {% endif -%}
            {% if [res.node.database,res.node.schema,role] not in schema_permissions -%}
                grant usage on schema {{ res.node.database }}.{{ res.node.schema }} to role {{ project_reader_role }};
                {% do schema_permissions.append([res.node.database,res.node.schema,role]) -%}
            {% endif -%}
        {% endset %}

      {% if res.status == "success" -%}
        {% do log(grant_sql, info=True) %}
        {% do run_query(grant_sql) %}
      {% else -%}
        {% do log("Skipping node '" ~ res.node.name ~ "' (build status: '" ~ res.status ~ "') ", info=True) -%}
      {% endif -%}

    {% endfor %}
{%- endmacro %}
