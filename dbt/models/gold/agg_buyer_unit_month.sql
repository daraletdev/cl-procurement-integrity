{{ config(location=layer_path('gold')) }}

select
    buyer_unit_code,
    sent_month,
    order_type,
    count(*) as order_count,
    count(distinct supplier_code) as supplier_count,
    sum(total_amount_clp) as total_amount_clp,
    sum(total_amount_utm) as total_amount_utm
from {{ ref('fct_purchase_orders') }}
group by buyer_unit_code, sent_month, order_type
