{{ config(schema='silver', location=layer_path('silver')) }}

-- One row per Compra Ágil quotation process found in the API.
select
    quotation_code,
    try_cast(detail ->> '$.id_orden_compra' as bigint) as order_id,
    detail ->> '$.nombre' as quotation_name,
    detail ->> '$.descripcion' as quotation_description,
    detail ->> '$.estado.codigo' as status,
    detail ->> '$.convocatoria.descripcion' as call_round,
    try_strptime(detail ->> '$.fechas.fecha_publicacion', '%Y-%m-%d %H:%M') as published_at,
    try_strptime(detail ->> '$.fechas.fecha_cierre', '%Y-%m-%d %H:%M') as closed_at,
    try_strptime(detail ->> '$.fechas.fecha_cancelacion', '%Y-%m-%d %H:%M') as cancelled_at,
    detail ->> '$.presupuesto.moneda' as budget_currency,
    try_cast(detail ->> '$.presupuesto.monto_disponible_clp' as double) as budget_clp,
    detail ->> '$.institucion.organismo_comprador' as buyer_org_name,
    detail ->> '$.institucion.rut' as buyer_rut,
    detail ->> '$.institucion.unidad_compra' as buyer_unit_name,
    try_cast(detail ->> '$.resumen.total_ofertas_recibidas' as integer) as offers_received,
    coalesce(json_array_length(detail, '$.proveedores_cotizando'), 0) as bid_count,
    len(requested) as requested_lines,
    -- What was asked for as one comparable key: product codes, quantities and units.
    -- Two quotations with the same key asked for exactly the same thing.
    case
        when len(requested) > 0
            then md5(array_to_string(list_sort(list_transform(
                requested,
                lambda item: concat_ws(
                    ':',
                    item ->> '$.codigo_producto',
                    item ->> '$.cantidad',
                    coalesce(item ->> '$.unidad_medida', '')
                )
            )), '|'))
    end as request_key,
    -- The first lines of the request, to read next to the key.
    array_to_string(list_transform(
        requested[:3],
        lambda item: concat_ws(
            ' ', item ->> '$.cantidad', item ->> '$.unidad_medida', item ->> '$.nombre'
        )
    ), '; ') as request_summary,
    -- Every product asked for in quantity 1: a price-per-unit request, where the same
    -- key can stand for different purchases.
    list_bool_and(list_transform(
        requested, lambda item: try_cast(item ->> '$.cantidad' as double) = 1
    )) as unit_quantities_only,
    regexp_matches(
        lower(coalesce(detail ->> '$.nombre', '') || ' ' || coalesce(detail ->> '$.descripcion', '')),
        '100\s*utm'
    ) as mentions_cap,
    -- Names of the attachments the API lists; the files themselves are not served.
    list_transform(
        json_extract(detail, '$.documentos[*]'), lambda document: document ->> '$.nombre'
    ) as document_names,
    fetched_at
from (
    select *, json_extract(detail, '$.productos_solicitados[*]') as requested
    from {{ ref('stg_compra_agil__details') }}
)
where http_status = 200
