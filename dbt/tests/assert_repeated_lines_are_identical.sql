-- `order_lines` keeps the first published row of each line id. That is only sound
-- if rows sharing a line id are copies of the same line in the same file.
select line_id
from {{ ref('stg_oc_bulk__lines') }}
where line_id is not null
group by line_id
having
    count(distinct order_id) > 1
    or count(distinct source_period) > 1
    or count(distinct product_code) > 1
    or count(distinct quantity) > 1
    or count(distinct unit_price_net) > 1
    or count(distinct line_net_amount) > 1
