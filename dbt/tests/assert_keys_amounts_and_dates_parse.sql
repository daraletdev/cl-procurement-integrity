-- Typing must not turn a published value into a null without anyone noticing.
select raw_order_id, raw_line_id
from {{ ref('stg_oc_bulk__lines') }}
where
    order_id is null
    or (line_id is null and raw_line_id <> 'NA')
    or (total_amount_clp is null and raw_total_amount_clp <> 'NA')
    or (sent_date is null and raw_sent_date <> 'NA')
