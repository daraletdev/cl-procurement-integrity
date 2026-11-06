# Fase 6 — Grafo enfocado: quién cotiza con quién

Fecha: 13-10-2026. Fuente de los datos: Dirección ChileCompra.

> Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.

Se reproduce con:

```
docker compose up -d
uv run cpi graph-build
uv run cpi dossier --top 50
```

`graph-build` borra el grafo y lo carga completo desde gold (unos 35 segundos), calcula la analítica y deja los resultados en `data/graph/`.

## 1. Qué contiene

El grafo no copia la bodega. Contiene los casos con score de 0,6 o más (ambas versiones de la regla), sus órdenes, todas las cotizaciones consultadas en la API con sus ofertas, y las unidades de compra y proveedores que aparecen en ellas.

| Nodo | Cantidad | Clave |
|---|---|---|
| `Case` | 6.424 | `id` |
| `Order` | 37.900 | `id` |
| `Quotation` | 4.596 | `code` |
| `Supplier` | 1.750 | `code` |
| `BuyerUnit` | 629 | `code` |

| Relación | Cantidad | Significado |
|---|---|---|
| `(BuyerUnit)-[:ISSUED]->(Order)` | 37.900 | La unidad emitió la orden |
| `(Order)-[:AWARDED_TO]->(Supplier)` | 37.900 | Proveedor de la orden |
| `(Case)-[:INCLUDES]->(Order)` | 37.900 | Órdenes del caso |
| `(Supplier)-[:BID_ON]->(Quotation)` | 9.138 | El proveedor cotizó; guarda cuántas ofertas envió, la menor y si fue seleccionado |
| `(Order)-[:FROM_QUOTATION]->(Quotation)` | 4.588 | Cotización que terminó en la orden |
| `(BuyerUnit)-[:REQUESTED]->(Quotation)` | 4.588 | Unidad que pidió la cotización |
| `(Supplier)-[:CO_BID]->(Supplier)` | 3.831 | Derivada: cotizaron en un mismo proceso; guarda en cuántos |

Ocho cotizaciones no tienen orden ni unidad asociada, porque la orden que informa la API no está en la descarga masiva. 9 proveedores solo aparecen cotizando: la descarga masiva no los conoce y su nombre viene de la API.

## 2. Cómo se carga

- Cada tabla sale de una consulta sobre gold (`graph/extract.py`) y entra en lotes de 5.000 filas, uno a la vez.
- Al terminar, la carga cuenta lo que hay en Neo4j por etiqueta y por tipo de relación y lo compara con lo extraído. Si difiere, falla. Una relación cuyo extremo no existe no se crea, y ese conteo es lo que lo detecta.
- No hay carga en paralelo ni `MERGE` compartidos, que eran el problema del sistema anterior.

## 3. Analítica

Dos proveedores quedan unidos cuando cotizaron en un mismo proceso. Sobre esa red:

- **Comunidades** (Leiden, ponderado por procesos compartidos, semilla fija y un hilo). La red se proyecta ordenada por código para que dos reconstrucciones den el mismo resultado; se verificó reconstruyendo dos veces.
- **PageRank** ponderado, como medida de cuán central es un proveedor en esa red.

| | |
|---|---|
| Proveedores que cotizaron | 636 |
| Coincidieron con al menos otro | 612 |
| Nunca coincidieron con otro | 24 |
| Mediana de proveedores con los que coincide cada uno | 7 |
| Comunidades de dos o más | 28 |
| Comunidades de diez o más | 14, con 564 proveedores |
| Comunidad más grande | 107 proveedores |

Resultados en `data/graph/supplier_metrics.parquet` (una fila por proveedor que cotizó) y `data/graph/case_neighborhoods.parquet` (una fila por caso).

## 4. Vecindario de cada caso

Cada expediente incluye ahora:

- cuántos casos tiene el mismo proveedor, en cuántas unidades, y cuántos con esta misma unidad;
- cuántos casos tiene la unidad y con cuántos proveedores;
- qué otros proveedores cotizaron en las cotizaciones del caso y en cuántas;
- con cuántos proveedores coincidió el proveedor del caso y el tamaño de su comunidad.

Algunas cifras del conjunto:

| | Casos |
|---|---|
| En el grafo | 6.424 |
| Con al menos una cotización consultada | 637 |
| De ellos, con otros proveedores cotizando | 479 |
| De ellos, sin ningún otro proveedor | 158 |
| Con otro caso de la misma unidad y proveedor | 4.672 |
| Con diez o más casos de la misma unidad y proveedor | 2.343 |

La repetición es lo más marcado: en casi tres de cada cuatro casos, la misma unidad y el mismo proveedor tienen al menos otro caso. Un proveedor llega a 366 casos en 26 unidades de compra.

## 5. Un patrón para revisar en la Fase 7

33 proveedores cotizaron 20 veces o más sin ser seleccionados nunca; el que más, 179 veces. Otros 14 fueron seleccionados en todas sus cotizaciones (20 o más).

Esto **no se puede interpretar todavía**. Las cotizaciones del grafo son las de casos ya marcados, donde por construcción gana siempre el mismo proveedor: quien cotiza contra él aparece perdiendo siempre. Para saber si un proveedor pierde más de lo esperable hace falta ver sus cotizaciones en procesos que no son casos. Queda como pregunta para el módulo de colusión, con líneas base.

## 6. Límites

- **Muestra sesgada.** Solo hay cotizaciones de casos v2 con score alto. Las comunidades describen quién coincidió con quién en esos procesos; no son mercados ni grupos coordinados.
- **Sin cotizaciones de 2024.** La API no las tiene, así que los casos de la versión 1 no tienen ofertas en el grafo.
- **Coincidir es normal.** Dos proveedores del mismo rubro y ciudad coinciden a menudo sin ninguna coordinación.
- **Casos de ambas versiones juntos.** Los conteos de "casos del proveedor" suman 2020–2026.
