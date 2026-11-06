{{ config(schema='silver', location=layer_path('silver')) }}

-- One row per supplier quote inside a quotation process.
with bids as (

    select
        quotation_code,
        unnest(json_extract(detail, '$.proveedores_cotizando[*]')) as bid
    from {{ ref('stg_compra_agil__details') }}
    where http_status = 200

)

select
    try_cast(bid ->> '$.id_cotizacion' as bigint) as bid_id,
    quotation_code,
    bid ->> '$.codigo_empresa' as supplier_code,
    bid ->> '$.codigo_sucursal_empresa' as supplier_branch_code,
    bid ->> '$.razon_social' as supplier_name,
    bid ->> '$.rut_proveedor' as supplier_rut,
    (bid ->> '$.es_emt') = '1' as is_small_business,
    try_cast(bid ->> '$.fecha_creacion' as timestamptz) as created_at,
    try_cast(bid ->> '$.valor_neto' as double) as net_amount,
    try_cast(bid ->> '$.monto_total' as double) as total_amount,
    (bid ->> '$.proveedor_seleccionado') = '1' as is_selected,
    -- State 3 is a quote the buyer declared inadmissible; the API gives the reason.
    (bid ->> '$.estado') = '3' as is_rejected,
    bid ->> '$.justificacion_inadmisibilidad' as rejection_reason
from bids
