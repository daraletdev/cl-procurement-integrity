{{ config(location=layer_path('gold')) }}

-- One row per supplier code. Descriptive columns come from the supplier's most
-- recent order; orders published without a supplier are left out.
select
    supplier_code,
    arg_max(supplier_name, order_id) as supplier_name,
    arg_max(supplier_branch_rut, order_id) as supplier_rut,
    arg_max(supplier_activity, order_id) as supplier_activity,
    arg_max(supplier_commune, order_id) as supplier_commune,
    arg_max(supplier_region, order_id) as supplier_region,
    min(sent_date) as first_order_date,
    max(sent_date) as last_order_date,
    count(*) as order_count
from {{ ref('orders') }}
where supplier_code is not null
group by supplier_code
