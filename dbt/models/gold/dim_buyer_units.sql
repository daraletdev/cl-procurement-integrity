{{ config(location=layer_path('gold')) }}

-- One row per purchasing unit, the buyer key used everywhere downstream. A RUT is
-- not a buyer: one RUT can cover many units and several organisms. Descriptive
-- columns come from the unit's most recent order (order ids grow over time).
select
    buyer_unit_code,
    arg_max(buyer_unit_name, order_id) as buyer_unit_name,
    arg_max(buyer_unit_rut, order_id) as buyer_unit_rut,
    arg_max(buyer_org_code, order_id) as buyer_org_code,
    arg_max(buyer_org_name, order_id) as buyer_org_name,
    arg_max(buyer_sector, order_id) as buyer_sector,
    arg_max(buyer_city, order_id) as buyer_city,
    arg_max(buyer_region, order_id) as buyer_region,
    min(sent_date) as first_order_date,
    max(sent_date) as last_order_date,
    count(*) as order_count
from {{ ref('orders') }}
group by buyer_unit_code
