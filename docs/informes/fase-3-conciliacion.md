# Fase 3 — Conciliación de silver y gold con las cifras del sistema anterior

Fecha: 11-10-2026. Datos: descarga masiva de órdenes de compra de ChileCompra, 2018-01 a 2026-10 (106 meses). Fuente de los datos: Dirección ChileCompra.

Todo lo que sigue se reproduce con:

```
uv run cpi ingest-bulk --start 2018-01 --end 2026-10
uv run cpi fetch-utm
uv run cpi build
```

Las consultas se corren sobre `data/warehouse.duckdb` (esquemas `silver` y `gold`).

## 1. Qué hay ahora

| Cifra | Valor |
|---|---|
| Líneas publicadas (bronze) | 45.694.682 |
| Líneas en silver, sin copias repetidas ni órdenes sin ítems | 45.694.036 |
| Órdenes de compra | 16.892.897 |
| Unidades de compra | 7.663 |
| RUT de compradores distintos | 2.182 |
| Organismos públicos | 1.246 |
| Proveedores | 249.574 |
| Monto total en pesos | $201 billones (millones de millones) |
| Rango de fechas de envío | 01-01-2018 a 09-10-2026 |

Solo para 2025, que es el año que cubría el sistema anterior:

| Cifra 2025 | Valor |
|---|---|
| Líneas | 5.141.226 |
| Órdenes | 1.856.071 |
| Unidades de compra | 5.776 |
| RUT de compradores | 2.010 |
| Organismos | 1.165 |
| Proveedores | 75.653 |

## 2. Diferencias con las cifras anteriores

| Cifra anterior | Qué era en realidad | Valor correcto para 2025 |
|---|---|---|
| 1.649.920 "transacciones" | Líneas de ítem, no órdenes, y solo un tercio de las publicadas | 1.856.071 órdenes, 5.141.226 líneas |
| 1.976 "organismos" | RUT de compradores | 2.010 RUT, que corresponden a 5.776 unidades de compra y 1.165 organismos |
| 49.020 proveedores | Proveedores del tercio de líneas que se cargó | 75.653 |
| 2.214 casos y $291,7 mil millones | Sumaba el total de la orden una vez por cada línea | Se recalcula en la Fase 4 con reglas versionadas |
| Caso emblema, "144 OC" | Una sola orden con 144 líneas | 1 orden, $5.803.094, 84,96 UTM |

**Por qué el sistema anterior tenía un tercio de las líneas.** Los cuadernos antiguos muestran que se descargaron los 12 meses de 2025, que hoy suman 5,14 millones de líneas. Los filtros del limpiador anterior (estado válido, monto positivo, fecha de aceptación) descartan menos del 1 %, así que no explican la diferencia. Ningún subconjunto de meses reproduce exactamente 1.649.920: enero a abril da 1.594.197 y enero a mayo 2.029.219. La causa exacta no se puede establecer, porque los archivos de entonces ya no existen (ChileCompra los reemplazó el 17-09-2026) y el sistema anterior no guardaba conteos por etapa. Las dos pérdidas posibles que sí están en el código son la lectura del CSV con pandas sin tratar los saltos de línea ni la codificación real, y la carga a Neo4j en paralelo sin revisar los lotes fallidos.

**Caso emblema en gold.** La orden `3365-52-AG25` (id 52395810) aparece una vez: $5.803.094,5 en total, $4.876.550 neto, 144 líneas que suman exactamente el neto, cotización `3365-34-COT25`, 84,96 UTM de abril de 2025. Queda bajo el tope de 100 UTM vigente a esa fecha.

```sql
select order_id, order_code, sent_date, total_amount_clp, net_amount_clp,
       total_amount_utm, line_count, lines_net_amount, quotation_code
from gold.fct_purchase_orders
where order_code = '3365-52-AG25';
```

## 3. Hallazgos al construir silver

**El código de la orden no es único.** 144 códigos (`Codigo`) corresponden cada uno a dos órdenes distintas: otra fecha, otro proveedor, otro monto. La clave real es la columna numérica `ID`: identifica 16.892.897 órdenes, cada una en un solo mes y con las mismas columnas de orden en todas sus líneas. Silver usa `ID` como clave; el plan original de "quedarse con la versión más reciente" de una orden repetida era incorrecto, porque no son versiones.

**Líneas repetidas.** 312 ítems aparecen copiados varias veces dentro de la misma orden (651 filas), con valores idénticos; silver conserva una. 307 órdenes se publicaron sin ítems y quedan con cero líneas.

**El tope de Compra Ágil se ve en los datos.** Con el monto total de la orden (impuestos incluidos) convertido con la UTM del mes de envío:

| Año | Órdenes de Compra Ágil | Mediana (UTM) | Sobre 30 UTM | Sobre 100 UTM |
|---|---|---|---|---|
| 2020 | 182.900 | 8,3 | 15 | 0 |
| 2021 | 425.822 | 8,7 | 33 | 0 |
| 2022 | 630.065 | 8,7 | 35 | 0 |
| 2023 | 721.979 | 8,5 | 48 | 0 |
| 2024 | 745.717 | 8,5 | 4.306 | 7 |
| 2025 | 780.232 | 10,1 | 170.755 | 69 |
| 2026 | 524.833 | 9,9 | 117.912 | 34 |

Casi ninguna orden supera el tope vigente a su fecha (30 UTM hasta el 11-12-2024, 100 UTM después). Eso respalda dos decisiones: que el tope se mide sobre el total con impuestos y que la serie de UTM está bien aplicada. Las pocas órdenes sobre el tope requieren revisión aparte y no se interpretan aquí.

## 4. Advertencias de las pruebas de datos

El build corre 34 pruebas; 30 pasan y 4 quedan como advertencia. Las advertencias se dejan a la vista, no se corrigen ni se descartan filas.

| Prueba | Resultado | Lectura |
|---|---|---|
| Las líneas explican el neto de la orden | 7.263 órdenes no cuadran (0,04 %) | 6.422 son de Convenio Marco; 292 son de Compra Ágil. El monto de la orden sigue siendo el dato de referencia. |
| Monto de línea no negativo | 2.867 líneas | No investigadas; la mayoría está en órdenes SE y de Compra Coordinada. |
| Monto total no negativo | 1 orden | `2832-3368-SE25`, total de −1,19 pesos. |
| Código de orden presente | 2 órdenes | Convenio Marco de 2019 y 2020 publicadas sin código. |

La cuadratura acepta tres formas de explicar el neto: suma de líneas, suma de líneas con descuentos y cargos de la orden, o suma de líneas con descuentos y cargos de línea (así vienen las órdenes antiguas de Convenio Marco). Con solo la primera no cuadraban 651.929 órdenes.

## 5. Límites

- La serie de UTM viene de `mindicador.cl` y no se contrastó mes a mes contra la tabla del SII. El respaldo es indirecto: con esta serie, los montos de Compra Ágil se detienen justo en el tope legal (tabla de la sección 3).
- El código de cotización se extrae del nombre de la orden y solo aparece en 2.337.606 de las 4.011.548 órdenes de Compra Ágil.
- Las cifras describen lo que ChileCompra publica en la descarga masiva; no se contrastaron contra otra fuente.

Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.
