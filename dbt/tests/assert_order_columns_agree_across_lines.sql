-- `orders` takes order-level values from any line of the order. That is only
-- sound if every line of an order carries the same values.
select order_id
from {{ ref('stg_oc_bulk__lines') }}
group by order_id
having
    count(distinct order_code) > 1
    or count(distinct sent_date) > 1
    or count(distinct status) > 1
    or count(distinct total_amount_clp) > 1
    or count(distinct net_amount) > 1
    or count(distinct buyer_unit_code) > 1
    or count(distinct supplier_code) > 1
    or count(distinct source_period) > 1
