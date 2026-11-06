{{ config(location=layer_path('silver')) }}

-- One row per order line. The source repeats some lines verbatim inside the same
-- order, so only the first published row of each line is kept
-- (`assert_repeated_lines_are_identical` checks the copies match). Orders
-- published without items (`IDItem` = 'NA') have no rows.
with first_rows as (

    select
        line_id,
        min(source_row) as source_row
    from {{ ref('stg_oc_bulk__lines') }}
    where line_id is not null
    group by line_id

)

select
    lines.line_id,
    lines.order_id,
    lines.category_code,
    lines.category_name,
    lines.product_code,
    lines.product_name,
    lines.rubro_n1,
    lines.rubro_n2,
    lines.rubro_n3,
    lines.buyer_specification,
    lines.supplier_specification,
    lines.quantity,
    lines.unit_of_measure,
    lines.line_currency,
    lines.unit_price_net,
    lines.line_charge_amount,
    lines.line_discount_amount,
    lines.line_net_amount,
    lines.source_period
from {{ ref('stg_oc_bulk__lines') }} as lines
inner join first_rows
    on lines.line_id = first_rows.line_id and lines.source_row = first_rows.source_row
