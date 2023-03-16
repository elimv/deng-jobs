{% macro create_audit_table() %}
{% if not var('is_testing', false) %}
  create table if not exists dwh._dbt.audit
    (event_name text, event_timestamp timestamp, event_database text, event_schema text, event_table text)
{% endif %}

{% endmacro %}


{% macro audit_event(this, message) %}
{% if not var('is_testing', false) %}
  insert into dwh._dbt.audit
    (event_name, event_timestamp, event_database, event_schema, event_table)
    values ('{{message}}', current_timestamp(), '{{target.database}}', '{{this.schema}}', '{{this.name}}')
{% endif %}

{% endmacro %}
