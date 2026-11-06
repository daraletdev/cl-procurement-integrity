{# The bulk files write missing values as 'NA' or 'None'. #}
{% macro clean(column) %}nullif(nullif(nullif(trim({{ column }}), 'NA'), 'None'), ''){% endmacro %}

{# Decimal comma, sometimes scientific notation ('3e+05'). #}
{% macro to_number(column) %}try_cast(replace({{ clean(column) }}, ',', '.') as double){% endmacro %}

{% macro to_date(column) %}try_cast({{ clean(column) }} as date){% endmacro %}

{% macro to_bool(column) %}(case {{ clean(column) }} when 'Si' then true when 'No' then false end){% endmacro %}
