{{ config(location=layer_path('gold')) }}

-- Purchase fact at order grain. Amounts are in pesos and in UTM of the month the
-- order was sent, which is the unit the legal thresholds are written in.
with lines as (

    select
        order_id,
        count(*) as line_count,
        sum(line_net_amount) as lines_net_amount,
        arg_max(product_code, line_net_amount) as main_product_code,
        arg_max(product_name, line_net_amount) as main_product_name,
        arg_max(rubro_n1, line_net_amount) as main_rubro_n1
    from {{ ref('order_lines') }}
    group by order_id

),

orders as (

    select
        *,
        date_trunc('month', sent_date)::date as sent_month,
        -- Net amount is published in the order currency only.
        case
            when currency = 'CLP' then net_amount
            when total_amount <> 0 then net_amount * total_amount_clp / total_amount
        end as net_amount_clp
    from {{ ref('orders') }}

)

select
    orders.order_id,
    orders.order_code,
    orders.order_url,
    orders.order_name,
    orders.order_type,
    orders.is_compra_agil,
    orders.is_direct_award,
    orders.quotation_code,
    orders.tender_code,
    orders.status,
    orders.created_date,
    orders.sent_date,
    orders.sent_month,
    orders.accepted_date,
    orders.cancelled_date,
    orders.buyer_unit_code,
    orders.buyer_org_code,
    orders.supplier_code,
    orders.currency,
    orders.total_amount_clp,
    orders.net_amount_clp,
    utm.utm_clp,
    orders.total_amount_clp / utm.utm_clp as total_amount_utm,
    orders.net_amount_clp / utm.utm_clp as net_amount_utm,
    coalesce(lines.line_count, 0) as line_count,
    lines.lines_net_amount,
    lines.main_product_code,
    lines.main_product_name,
    lines.main_rubro_n1,
    orders.source_period
from orders
left join {{ ref('utm_monthly') }} as utm on orders.sent_month = utm.month
left join lines on orders.order_id = lines.order_id
