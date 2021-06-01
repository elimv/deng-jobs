--This macro is to return hotelnet address in case of BAR else agency address from databasee

{% macro extract_agency_address(ext_id,fixed_val,db_val ) %}
CASE WHEN {{ ext_id }} = 'BAR'
		THEN '{{ fixed_val }}'
	ELSE REPLACE({{ db_val }}, '"')
    END 
{% endmacro %}

--This macro is to check if the address fields have NULL or blank and use data from address field
{% macro get_address_details(db_val ,store_address) %}
CASE WHEN ( LENGTH( {{ db_val }} ) = 0 OR {{ db_val }} IS NULL )
		THEN {{ store_address }}
	ELSE {{ db_val }} 
END 
{% endmacro %}
