{% macro remove_fivetran_deleted_rows() -%}
{# This macro is used to standardize removing the records that are deleted upstream systems #}

COALESCE(_fivetran_deleted, FALSE) = FALSE

{% endmacro %}