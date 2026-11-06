{{ config(location=layer_path('silver')) }}

-- One row per purchase order. The published key is the numeric `ID`: the visible
-- code (`Codigo`) is reused by a few unrelated orders, so it is not unique.
-- Order-level columns repeat on every line, so the order is read from its first
-- published row; `assert_order_columns_agree_across_lines` checks that every line
-- of an order really carries the same values. Picking one row by position keeps
-- memory flat, where aggregating every wide column per order does not.
with first_rows as (

    select
        order_id,
        min(source_row) as source_row
    from {{ ref('stg_oc_bulk__lines') }}
    group by order_id

)

select
    lines.order_id,
    lines.order_code,
    lines.order_url,
    lines.order_name,
    lines.order_description,
    lines.order_type,
    lines.order_type_name,
    lines.order_origin,
    lines.is_direct_award,
    lines.is_compra_agil,
    lines.purchase_plan_code,
    -- Compra Ágil orders name the quotation they come from in free text.
    nullif(regexp_extract(lines.order_name, '\d+-\d+-COT\d{2}'), '') as quotation_code,
    lines.status,
    lines.supplier_status,
    lines.created_date,
    lines.sent_date,
    lines.accepted_date,
    lines.cancellation_requested_date,
    lines.cancelled_date,
    lines.last_modified_date,
    lines.currency,
    lines.total_amount,
    lines.total_amount_clp,
    lines.net_amount,
    lines.tax_amount,
    lines.discount_amount,
    lines.charge_amount,
    lines.vat_rate,
    lines.funding,
    lines.tender_code,
    lines.framework_agreement_code,
    lines.buyer_unit_code,
    lines.buyer_unit_name,
    lines.buyer_unit_rut,
    lines.buyer_org_code,
    lines.buyer_org_name,
    lines.buyer_sector,
    lines.buyer_city,
    lines.buyer_region,
    lines.supplier_code,
    lines.supplier_name,
    lines.supplier_branch_code,
    lines.supplier_branch_name,
    lines.supplier_branch_rut,
    lines.supplier_activity,
    lines.supplier_commune,
    lines.supplier_region,
    lines.source_period
from {{ ref('stg_oc_bulk__lines') }} as lines
inner join first_rows
    on lines.order_id = first_rows.order_id and lines.source_row = first_rows.source_row
