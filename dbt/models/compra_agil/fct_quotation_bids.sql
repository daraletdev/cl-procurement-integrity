{{ config(schema='gold', location=layer_path('gold')) }}

-- One row per supplier and quotation process: a supplier can send several bids to
-- one process. This is the grain the collusion screens work on, with the buyer unit
-- and product class of the order the process ended in.
with bids as (

    select
        quotation_code,
        supplier_code,
        any_value(supplier_name) as supplier_name,
        any_value(supplier_rut) as supplier_rut,
        count(*) as bid_count,
        min(total_amount) as lowest_bid_clp,
        max(case when is_selected then total_amount end) as selected_bid_clp,
        bool_or(is_selected) as is_selected
    from {{ ref('quotation_bids') }}
    where supplier_code is not null
    group by quotation_code, supplier_code

)

select
    bids.quotation_code || '|' || bids.supplier_code as supplier_bid_key,
    bids.quotation_code,
    bids.supplier_code,
    bids.supplier_name,
    bids.supplier_rut,
    bids.bid_count,
    bids.lowest_bid_clp,
    bids.selected_bid_clp,
    bids.is_selected,
    quotations.published_at,
    quotations.bidder_count,
    quotations.order_id,
    orders.buyer_unit_code,
    orders.main_product_code,
    orders.main_rubro_n1
from bids
inner join {{ ref('fct_quotations') }} as quotations
    on bids.quotation_code = quotations.quotation_code
left join {{ ref('fct_purchase_orders') }} as orders
    on quotations.order_id = orders.order_id
