-- Each bulk file holds the orders sent in its month.
select order_id
from {{ ref('orders') }}
where strftime(sent_date, '%Y-%m') <> source_period
