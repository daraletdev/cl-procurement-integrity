{% macro data_dir() %}{{ env_var('CPI_DATA_DIR', 'data') }}{% endmacro %}

{# Parquet file behind an external model: <data_dir>/<layer>/<model>.parquet #}
{% macro layer_path(layer) %}{{ data_dir() }}/{{ layer }}/{{ this.name }}.parquet{% endmacro %}

{# Use the configured schema name as is, instead of prefixing it with the target schema. #}
{% macro generate_schema_name(custom_schema_name, node) %}
    {{- custom_schema_name | trim if custom_schema_name else target.schema -}}
{% endmacro %}
