{{ config(schema='gold', location=layer_path('gold')) }}

-- Quotation process at the grain used to review a case: how long it was open, how
-- its budget compares with the UTM of the month, and how many suppliers quoted.
with bids as (

    select
        quotation_code,
        count(distinct supplier_code) as bidder_count,
        min(total_amount) as lowest_bid_clp,
        max(case when is_selected then total_amount end) as selected_bid_clp,
        max(case when is_selected then supplier_code end) as selected_supplier_code,
        max(case when is_selected then supplier_name end) as selected_supplier_name,
        count(*) filter (where is_rejected) as rejected_bid_count,
        -- Why the cheapest quote lost, when the buyer declared it inadmissible.
        arg_min(case when is_rejected then rejection_reason end, total_amount)
            as lowest_bid_rejection
    from {{ ref('quotation_bids') }}
    group by quotation_code

)

select
    quotations.quotation_code,
    quotations.order_id,
    quotations.quotation_name,
    quotations.quotation_description,
    quotations.status,
    quotations.call_round,
    quotations.published_at,
    quotations.closed_at,
    date_diff('minute', quotations.published_at, quotations.closed_at) / 60 as hours_open,
    quotations.budget_clp,
    quotations.budget_clp / utm.utm_clp as budget_utm,
    coalesce(bids.bidder_count, 0) as bidder_count,
    bids.lowest_bid_clp,
    bids.selected_bid_clp,
    bids.selected_supplier_code,
    bids.selected_supplier_name,
    bids.selected_bid_clp <= bids.lowest_bid_clp as selected_is_lowest,
    coalesce(bids.rejected_bid_count, 0) as rejected_bid_count,
    bids.lowest_bid_rejection,
    quotations.requested_lines,
    quotations.request_key,
    quotations.request_summary,
    quotations.unit_quantities_only,
    quotations.mentions_cap,
    quotations.document_names,
    quotations.fetched_at
from {{ ref('quotations') }} as quotations
left join bids on quotations.quotation_code = bids.quotation_code
left join {{ ref('utm_monthly') }} as utm
    on date_trunc('month', quotations.published_at)::date = utm.month
