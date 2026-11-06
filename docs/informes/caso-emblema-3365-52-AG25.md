# Verificación del caso emblema: Regimiento N° 6 "Chacabuco" → MOSIL (abril 2025)

Fecha de verificación: 11-10-2026.

## Conclusión

El caso publicado como "144 órdenes de compra idénticas por $702.223.200" **no existe como tal**. Es **una sola orden de compra**, `3365-52-AG25`, con **144 líneas de ítem** y un total de **$5.803.094** (neto $4.876.550). El sistema anterior sumó el total de la orden una vez por cada línea.

Con los datos disponibles, esta compra no presenta el patrón de fragmentación que se le atribuyó.

## Qué dicen las fuentes

| Dato | Publicado antes | Dato de origen |
|---|---|---|
| Órdenes de compra | 144 | 1 (`3365-52-AG25`) |
| Líneas de ítem | — | 144 |
| Monto | $702.223.200 | $5.803.094 total, $4.876.550 neto |
| "Monto idéntico en las 144" | $4.876.550 cada una | 126 montos de línea distintos, entre $3.747 y $184.400 en la muestra revisada |
| Cotización de origen | `3365-52-COT25` | `3365-34-COT25` |
| Contenido | "elementos de ferretería" repetidos | 144 artículos distintos de ferretería y electricidad |
| Fechas | 10-04-2025 | creada 24-03-2025, enviada 08-04-2025, aceptada 10-04-2025 |
| Estado | — | Recepción Conforme |

- Comprador: unidad de compra `4286` "Regimiento Nº 6 Chacabuco -R N° 6", organismo `111870` División Logística del Ejército, RUT 61.962.000-3.
- Proveedor: CONSTRUCTORA Y COMERCIALIZADORA MOSIL LIMITADA.

Fuentes consultadas:

1. Descarga masiva de órdenes de compra de abril 2025 (`oc-da/2025-4.zip`, ETag `0x8DF14C9917A92E2`, publicada el 17-09-2026). Fuente: Dirección ChileCompra.
2. API clásica de Mercado Público, `ordenesdecompra.json?codigo=3365-52-AG25`: devuelve 1 orden, `TotalNeto` 4.876.550, `Total` 5.803.094, `Items.Cantidad` 144.
3. API Compra Ágil v2, `/v2/compra-agil/3365-34-COT25`: **no se pudo consultar**; respondió 504 en tres intentos. Queda pendiente revisar cotizantes y presupuesto disponible.

## Por qué ocurrió

Cada fila de la descarga masiva es una **línea de orden**. Las columnas de la orden (`TotalNetoOC`, `Nombre`, fechas) se repiten en todas sus líneas.

El sistema anterior:

- tomó `TotalNetoOC` como monto de cada línea, en vez de `totalLineaNeto`;
- contó líneas como si fueran órdenes;
- comparó el nombre de la orden, que es igual en todas sus líneas, como "descripción idéntica";
- extrajo el código de la orden y lo trató como código de cotización, por lo que "una sola cotización" significaba "misma orden".

144 × $4.876.550 = $702.223.200, la cifra publicada.

## Efecto sobre las cifras generales

Reproducción aproximada de la regla anterior sobre el archivo de abril 2025 (Compra Ágil, par unidad de compra–proveedor, más de un registro y suma neta mayor a $66.000.000):

| Cálculo | Pares detectados | Monto |
|---|---|---|
| Sumando el total de la orden por cada línea (método anterior) | 711 | $103,4 mil millones |
| Sumando cada orden una vez | 18 | $2,0 mil millones |

La cifra de 2.214 casos y $291,7 mil millones para 2025 no debe citarse. El recálculo de todo el período corresponde a la Fase 3, con UTM mensual, montos en pesos y reglas por fecha.

Los 18 pares restantes tampoco son hallazgos: son el resultado de una regla provisoria y requieren la revisión de la Fase 4.

## Otros hechos observados en abril 2025

- 467.436 líneas corresponden a 161.770 órdenes. En Compra Ágil el promedio es 3 líneas por orden y el máximo 210.
- Hay órdenes en CLF, USD, UTM y EUR (cerca del 1,1%). `TotalNetoOC` viene en la moneda de la orden; `MontoTotalOC_PesosChilenos` viene convertido.
- Un mismo RUT agrupa hasta 188 unidades de compra, y otro RUT cubre 12 organismos distintos. El RUT no identifica al comprador.
- El archivo está en Windows-1252, no en Latin-1.

## Cómo reproducir

```bash
uv sync
uv run cpi ingest-bulk --start 2025-04 --end 2025-04
```

```sql
-- duckdb
SELECT Codigo,
       count(*)                       AS lineas,
       count(DISTINCT totalLineaNeto) AS montos_de_linea_distintos,
       any_value(TotalNetoOC)         AS neto_orden,
       any_value(MontoTotalOC)        AS total_orden,
       any_value(Nombre)              AS nombre
FROM 'data/bronze/oc_bulk/year=2025/month=04/data.parquet'
WHERE NombreProveedor ILIKE '%MOSIL%'
  AND UnidadCompra ILIKE '%CHACABUCO%'
GROUP BY Codigo;
```

## Advertencia metodológica

Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.
