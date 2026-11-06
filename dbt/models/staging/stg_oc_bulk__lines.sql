-- One row per published order line, renamed and typed. Nothing is filtered or
-- deduplicated here; `source_period` and `source_row` point back to the bronze row.
with raw as (

    select *
    from read_parquet(
        '{{ data_dir() }}/bronze/oc_bulk/year=*/month=*/data.parquet',
        union_by_name = true,
        filename = true,
        file_row_number = true
    )

)

select
    -- order
    try_cast("ID" as bigint) as order_id,
    {{ clean('"Codigo"') }} as order_code,
    {{ clean('"Link"') }} as order_url,
    {{ clean('"Nombre"') }} as order_name,
    {{ clean('"Descripcion/Obervaciones"') }} as order_description,
    {{ clean('"CodigoAbreviadoTipoOC"') }} as order_type,
    {{ clean('"DescripcionTipoOC"') }} as order_type_name,
    {{ clean('"ProcedenciaOC"') }} as order_origin,
    {{ to_bool('"EsTratoDirecto"') }} as is_direct_award,
    {{ to_bool('"EsCompraAgil"') }} as is_compra_agil,
    {{ clean('"CodigoProyectoPlanAnualCompras"') }} as purchase_plan_code,
    {{ clean('"Estado"') }} as status,
    {{ clean('"EstadoProveedor"') }} as supplier_status,
    {{ to_date('"FechaCreacion"') }} as created_date,
    {{ to_date('"FechaEnvio"') }} as sent_date,
    {{ to_date('"FechaAceptacion"') }} as accepted_date,
    {{ to_date('"FechaSolicitudCancelacion"') }} as cancellation_requested_date,
    {{ to_date('"FechaCancelacion"') }} as cancelled_date,
    {{ to_date('"fechaUltimaModificacion"') }} as last_modified_date,
    {{ clean('"TipoMonedaOC"') }} as currency,
    {{ to_number('"MontoTotalOC"') }} as total_amount,
    {{ to_number('"MontoTotalOC_PesosChilenos"') }} as total_amount_clp,
    {{ to_number('"TotalNetoOC"') }} as net_amount,
    {{ to_number('"Impuestos"') }} as tax_amount,
    {{ to_number('"Descuentos"') }} as discount_amount,
    {{ to_number('"Cargos"') }} as charge_amount,
    {{ to_number('"PorcentajeIva"') }} as vat_rate,
    {{ clean('"Financiamiento"') }} as funding,
    {{ clean('"CodigoLicitacion"') }} as tender_code,
    {{ clean('"Codigo_ConvenioMarco"') }} as framework_agreement_code,

    -- buyer
    {{ clean('"CodigoUnidadCompra"') }} as buyer_unit_code,
    {{ clean('"UnidadCompra"') }} as buyer_unit_name,
    {{ clean('"RutUnidadCompra"') }} as buyer_unit_rut,
    {{ clean('"CodigoOrganismoPublico"') }} as buyer_org_code,
    {{ clean('"OrganismoPublico"') }} as buyer_org_name,
    {{ clean('"sector"') }} as buyer_sector,
    {{ clean('"CiudadUnidadCompra"') }} as buyer_city,
    {{ clean('"RegionUnidadCompra"') }} as buyer_region,

    -- supplier
    {{ clean('"CodigoProveedor"') }} as supplier_code,
    {{ clean('"NombreProveedor"') }} as supplier_name,
    {{ clean('"CodigoSucursal"') }} as supplier_branch_code,
    {{ clean('"Sucursal"') }} as supplier_branch_name,
    {{ clean('"RutSucursal"') }} as supplier_branch_rut,
    {{ clean('"ActividadProveedor"') }} as supplier_activity,
    {{ clean('"ComunaProveedor"') }} as supplier_commune,
    {{ clean('"RegionProveedor"') }} as supplier_region,

    -- line
    try_cast({{ clean('"IDItem"') }} as bigint) as line_id,
    {{ clean('"codigoCategoria"') }} as category_code,
    {{ clean('"Categoria"') }} as category_name,
    {{ clean('"codigoProductoONU"') }} as product_code,
    {{ clean('"NombreroductoGenerico"') }} as product_name,
    {{ clean('"RubroN1"') }} as rubro_n1,
    {{ clean('"RubroN2"') }} as rubro_n2,
    {{ clean('"RubroN3"') }} as rubro_n3,
    {{ clean('"EspecificacionComprador"') }} as buyer_specification,
    {{ clean('"EspecificacionProveedor"') }} as supplier_specification,
    {{ to_number('"cantidad"') }} as quantity,
    {{ clean('"UnidadMedida"') }} as unit_of_measure,
    {{ clean('"monedaItem"') }} as line_currency,
    {{ to_number('"precioNeto"') }} as unit_price_net,
    {{ to_number('"totalCargos"') }} as line_charge_amount,
    {{ to_number('"totalDescuentos"') }} as line_discount_amount,
    {{ to_number('"totalLineaNeto"') }} as line_net_amount,

    -- lineage and raw values kept for the parsing tests
    regexp_extract(filename, 'year=(\d{4})', 1)
    || '-' || regexp_extract(filename, 'month=(\d{2})', 1) as source_period,
    file_row_number as source_row,
    "ID" as raw_order_id,
    "IDItem" as raw_line_id,
    "MontoTotalOC_PesosChilenos" as raw_total_amount_clp,
    "FechaEnvio" as raw_sent_date

from raw
