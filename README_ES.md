[English version](README.md)

# cl-procurement-integrity

**Revisión reproducible y explicable de las compras públicas de Chile en busca de patrones de fragmentación.**

El pipeline lee todas las órdenes de compra publicadas por Mercado Público desde 2018: 16,9 millones de órdenes y 45,7 millones de líneas, con datos hasta el 09-10-2026. Aplica reglas legales versionadas y entrega casos que se pueden rastrear hasta los datos de origen, la versión de la regla y la norma vigente a la fecha de la compra.

> Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.

---

## Hallazgos principales

| | |
|---|---|
| **682 casos prioritarios** | Con el tope actual de 100 UTM, la misma unidad de compra envió el mismo día 2 o más órdenes *idénticas* (mismos productos, cantidades y montos por línea) al mismo proveedor, cada una en el 90 % del tope o más. Los 682 casos suman 2.891 órdenes. |
| **2,1 veces más órdenes justo bajo el tope** | 29.923 órdenes de Compra Ágil están entre 95 y 100 UTM, contra unas 14.200 esperadas según las cuatro bandas anteriores. El amontonamiento estaba bajo las 30 UTM mientras ese fue el tope y pasó a las 100 UTM cuando cambió la norma. |
| **341 compras divididas desde la solicitud** | De los 637 casos con cotizaciones consultadas, en 341 la unidad publicó el mismo día 2 o más solicitudes de cotización *idénticas*, cada una con presupuesto en el 90 % del tope o más. En 72 de ellos el texto de la solicitud nombra el tope de 100 UTM. |

![Órdenes de Compra Ágil por banda bajo el tope de 100 UTM](docs/img/bunching-100-utm.es.svg)

---

## Corrección de mi propio titular

Una versión anterior de este proyecto tenía como caso emblema un regimiento que habría emitido "144 órdenes idénticas de $4,88 millones en un solo día" a un proveedor, $702 millones en total. **Ese caso era un error del ETL.**

- Es una sola orden de compra, `3365-52-AG25`, de $5,8 millones con 144 líneas. El pipeline anterior copiaba el total de la orden en cada línea.
- La regla anterior contaba cada línea como una orden. En abril de 2025 daba 711 pares de proveedores y $103,4 mil millones. Contando cada orden una vez quedan 18 pares y $2,0 mil millones.

La reconstrucción completa de este repositorio partió de ese error. La verificación está en [`docs/informes/caso-emblema-3365-52-AG25.md`](docs/informes/caso-emblema-3365-52-AG25.md). Las cifras anteriores quedan en `legacy/` solo como referencia y no se citan.

---

## El problema

En Chile la licitación pública es la regla general. La **Compra Ágil** es un procedimiento rápido por cotizaciones para compras pequeñas, con un tope de **30 UTM antes del 12-12-2024 y de 100 UTM desde esa fecha**.

Dividir una compra para quedar bajo ese tope está prohibido:

- **Ley 19.886** art. 7, inc. 2;
- **DS 661** art. 16 (antes, DS 250 art. 13);
- **Ley 18.575** art. 62 N°7, como falta a la probidad administrativa.

El **Observatorio ChileCompra** ya envía alertas automáticas de fragmentación a los organismos. Este proyecto no lo reemplaza: es un **complemento público, reproducible y explicable**. Cada regla, umbral y cifra se puede revisar y reconstruir con un comando.

---

## Cómo funciona

```
Descargas masivas de Mercado Público + API Compra Ágil v2 + API clásica
  → bronze   Parquet crudo e inmutable, con metadatos de extracción (ETag, filas)
  → silver   órdenes y líneas tipadas, montos en CLP               (dbt + DuckDB)
  → gold     hechos por orden, UTM del mes de la orden, cotizaciones (tests de dbt)
  → reglas   YAML versionado, evaluado según la fecha de la compra
  → casos    score, prioridad, nivel de evidencia y expediente por caso
  → grafo    Neo4j, solo para contexto relacional (co-cotización, vecindarios)
```

**Regla principal** (`rules/fragmentacion-compra-agil-v*.yaml`): marca las órdenes que cumplen todo esto.

- Comparten unidad de compra, proveedor y producto principal.
- Se enviaron con 7 días o menos de diferencia.
- Ninguna supera el tope, pero su suma sí.

La versión 1 aplica el tope de 30 UTM y la versión 2 el de 100 UTM. Cada versión cita su norma y sus fechas de vigencia.

**Niveles de evidencia.** Cada caso recibe un nivel y la lista de señales que lo justifican (`cpi classify`):

| Nivel | Señales | Casos v2 |
|---|---|---|
| Patrón fuerte | Órdenes o solicitudes idénticas el mismo día en el tope, o texto que nombra el tope ("si el monto supera las 100 UTM…") | 916 |
| Patrón compatible | La misma compra repetida, el mismo día o en días distintos | 1.650 |
| Explicación visible | La mitad o más de las órdenes nombran pacientes | 206 |
| Sin evidencia suficiente | Ninguna de las anteriores | 6.925 |

Dos reglas más amplias aumentan la cobertura, pero no se usan para priorizar:

- **Regla por proveedor:** misma unidad y proveedor, cualquier producto.
- **Regla anual:** misma unidad, proveedor y clase de producto en el año calendario, según la Directiva 35/2025 de ChileCompra.

---

## Validación y límites

| Control | Resultado |
|---|---|
| Primera muestra: 50 casos en 5 estratos, leídos contra los registros de la orden y, cuando se pudieron bajar, sus anexos | Score ≥ 0,6: 26/30 probables. Prioridad: 19/20. |
| Segunda muestra: 20 casos prioritarios y 20 no prioritarios, al azar, solo registros | 18/20 (90 %, IC 95 % 70–97 %) y 15/20 probables |
| Niveles de evidencia contra los 80 casos revisados | Patrón fuerte: 50/54 probables (93 %) |
| Casos que el Observatorio publicó como fragmentación | La regla principal alcanza 186 de 271 órdenes; la regla por proveedor, 227 |
| Órdenes amontonadas bajo el tope | 2,1 veces lo esperado, y el amontonamiento sigue al tope legal |

Lo que estas cifras **no** muestran:

- **La revisión no es independiente.** Los veredictos se redactaron con un asistente de IA a partir de los registros públicos. La autora contrastó 10 de los 40 de la segunda muestra con las páginas de Mercado Público y confirmó los 10; los demás siguen como propuesta. Quien redactó los veredictos veía el estrato de cada caso. Las muestras comparan señales; no estiman precisión poblacional.
- **Sin excepciones documentales.** Las excepciones del Observatorio (etapas programadas, entregas parciales, contingencias) no se pueden revisar con la descarga masiva. Todos los casos las llevan como pendientes de verificación.
- **Los pesos del score no están calibrados.** La prioridad ordena los casos; el score solo desempata.

El método completo está en [`docs/METHODOLOGY_ES.md`](docs/METHODOLOGY_ES.md); el protocolo y los resultados, en [`docs/validacion/`](docs/validacion/). Hay una validación externa en curso contra las alertas del Observatorio y las respuestas de los organismos.

---

## Reproducir

Requisitos: Python 3.11+, [uv](https://docs.astral.sh/uv/) y unos 15 GB de disco. Docker solo se necesita para el grafo.

```bash
git clone https://github.com/daraletdev/cl-procurement-integrity.git
cd cl-procurement-integrity
uv sync
cp .env.example .env               # el ticket de la API solo se usa para cotizaciones

uv run cpi ingest-bulk --start 2018-01 --end 2026-10   # bronze, ~6 GB
uv run cpi build                   # silver y gold con dbt (~11 min)
uv run cpi detect                  # casos, prioridad y niveles de evidencia
uv run cpi report-cases            # docs/informes/casos-fragmentacion.md
uv run cpi report-bunching         # docs/informes/tope-compra-agil.md y gráficos
uv run cpi dossier --top 20        # expedientes en data/dossiers/
```

Las cifras de este README salen de esos comandos, salvo las muestras de revisión (`cpi review-sample` y `cpi review-score`, con veredictos escritos a mano) y los conteos de cotizaciones, que necesitan la API de Compra Ágil (`cpi fetch-quotations`). `uv run dagster dev` corre los mismos pasos como assets programados. Los clientes de API llevan un presupuesto diario persistido bajo la cuota oficial de 10.000 peticiones y solo permiten cargas masivas entre las 22:00 y las 07:00, hora de Chile.

---

## Decisiones de diseño en 2 minutos

- **Primero el grano.** Una orden y una línea de orden son entidades distintas. Confundirlas produjo el titular falso de más arriba.
- **Una sola definición por regla.** Los umbrales viven en YAML versionado, con su norma y sus fechas de vigencia. Los montos se convierten con la UTM del mes de cada orden, nunca con un valor fijo.
- **El tope se mide sobre el total con impuestos.** Con ese monto casi ninguna orden supera el tope legal, lo que indica que es el monto que controla la plataforma.
- **DuckDB y Parquet para detectar, no una base de grafos.** Las ventanas y agregaciones son más simples y rápidas en SQL. Neo4j queda solo para preguntas relacionales.
- **Primero las señales determinísticas.** Los modelos de lenguaje son una señal opcional a futuro. Irían detrás de una interfaz y solo entrarían al score después de evaluarlos contra un set etiquetado a mano.

---

## Repositorio

```
src/cl_procurement_integrity/   ingesta, esquemas, detección, informes, expedientes, grafo, orquestación
rules/                          reglas versionadas (YAML)
dbt/                            modelos staging, silver y gold con tests
docs/informes/                  informes; la mayoría se regenera con un comando cpi
docs/validacion/                protocolo, muestras y resultados de la revisión
tests/                          pytest, incluido un build completo sobre un bronze sintético
legacy/                         sistema anterior, solo como referencia
```

## Trabajo futuro

- **Screens de colusión** sobre las cotizaciones de Compra Ágil: cotizaciones de relleno, rotación de ganadores y comunidades de co-cotización. El código y los tests existen; la carga de la línea base está en pausa.
- **Validación externa** contra las decisiones de los organismos sobre las alertas del Observatorio.
- **Modelos de similitud** para detectar "el mismo requerimiento" con otra redacción, evaluados contra un set etiquetado antes de usarlos.

## Licencia y datos

Código bajo [licencia MIT](LICENSE). Datos: Dirección ChileCompra (Mercado Público), usados según sus condiciones de uso. Si se publican datos sin modificar, hay que citar a la Dirección ChileCompra como fuente.
