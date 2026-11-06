{{ config(materialized='view', schema='staging') }}

-- Latest stored response per quotation code. Bronze is append-only, so a code
-- fetched more than once has several rows; codes the API does not know are kept
-- with their 404 so they are not requested again.
with raw as (

    select *
    from read_parquet('{{ data_dir() }}/bronze/compra_agil_detail/fetched=*/*.parquet')

)

select
    key as quotation_code,
    status as http_status,
    cast(fetched_at as timestamptz) as fetched_at,
    json_extract(payload, '$.payload') as detail
from raw
qualify row_number() over (partition by key order by fetched_at desc) = 1
