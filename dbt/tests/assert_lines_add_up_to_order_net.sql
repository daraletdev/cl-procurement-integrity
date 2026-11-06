{{ config(severity='warn') }}

-- Lines should explain the order's net amount: directly, after order-level
-- discounts and charges, or (older framework-agreement orders) before line-level
-- ones. Orders where none of that holds are listed, not dropped: the order total
-- stays the amount of record and line amounts are only used to describe the order.
with lines as (

    select
        order_id,
        sum(line_net_amount) as lines_net,
        sum(coalesce(line_discount_amount, 0)) as lines_discount,
        sum(coalesce(line_charge_amount, 0)) as lines_charge
    from {{ ref('order_lines') }}
    group by order_id

),

compared as (

    select
        orders.order_id,
        orders.order_code,
        orders.net_amount,
        lines.lines_net,
        greatest(1, 0.001 * abs(orders.net_amount)) as tolerance,
        coalesce(orders.charge_amount, 0) - coalesce(orders.discount_amount, 0) as order_adjustment,
        lines.lines_discount - lines.lines_charge as line_adjustment
    from {{ ref('orders') }} as orders
    inner join lines on orders.order_id = lines.order_id

)

select order_id, order_code, net_amount, lines_net
from compared
where
    lines_net is null
    or (
        abs(lines_net - net_amount) > tolerance
        and abs(lines_net + order_adjustment - net_amount) > tolerance
        and abs(lines_net + line_adjustment - net_amount) > tolerance
    )
