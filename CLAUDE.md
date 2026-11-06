# CLAUDE.md — cl-procurement-integrity

Pipeline forense sobre compras públicas de Chile (Mercado Público). Detecta fragmentación ilegal de compras y, como extensión, patrones de posible colusión entre proveedores.

Proyecto de portafolio orientado a roles de análisis de inteligencia y datos en defensa y seguridad europea (Europol, OCCRP, ICC). Debe demostrar buenas prácticas reales de ingeniería de datos y un razonamiento analítico trazable, no solo "que funcione".

El proyecto se llamaba Argos. El nombre actual del paquete es `cl_procurement_integrity`; no uses "Argos" en código ni documentación nuevos.

---

## Reglas de trabajo

1. Avanza **una fase a la vez**, en el orden de este documento. Al terminar cada fase, detente, resume lo hecho y espera aprobación.
2. Antes de escribir código en una fase, presenta un plan breve con los archivos que vas a tocar y las dudas abiertas.
3. Si algo de este documento contradice lo que encuentres en el código, en los datos o en la documentación oficial, avísame antes de seguir. No asumas que este documento tiene la razón.
4. Los secretos nunca van al repo. Los tickets van en `.env`, y `.env.example` queda sin valores.
5. Cada caso detectado tiene que poder explicarse con los datos de origen, la regla y la versión de la regla que lo generaron, y la norma vigente a la fecha de la compra.
6. Los hallazgos son **indicios estadísticos, no prueba de fraude ni de colusión**. El lenguaje en el código, los reportes y el README debe reflejarlo siempre ("patrón compatible con", "requiere verificación documental").
7. Presupuesto: infraestructura local o de capa gratuita. El gasto máximo es de USD 25 en créditos prepagados, sin suscripciones.

---

## Estado actual

**Reconstrucción desde cero (decidida el 11-10-2026).** El código anterior ("Argos") quedó en `legacy/` solo como referencia y se borra cuando el pipeline nuevo explique sus cifras. El paquete nuevo es `cl_procurement_integrity`. No se construye app por ahora: primero se ordenan los hallazgos; la exposición se decide al final.

Criterio de diseño transversal: **debe escalar sin reescribir**. Nada fijo por año, datos particionados por fuente/año/mes, una sola definición de cada regla y de cada umbral, y toda cifra publicada reproducible con un comando.

### Estructura del repo

```
src/cl_procurement_integrity/
  config.py     settings desde entorno/.env (pydantic-settings)
  ingest/       extracción a bronze (descargas masivas, APIs)
  schemas/      validación de payloads y contratos entre capas
  detection/    reglas versionadas y screens estadísticos
  orchestration/ assets, trabajos y horarios de Dagster
  warehouse.py  ejecuta dbt (silver y gold)
  graph/        extract.py (qué entra al grafo), load.py (carga verificada en Neo4j), analytics.py (comunidades, PageRank, vecindarios)
  dossiers/     expedientes por caso
  reports/      informes generados desde los casos (reproducibles con un comando)
rules/          reglas versionadas en YAML (una por versión)
dbt/            proyecto dbt-duckdb: models/staging, models/silver, models/gold, seeds/utm_monthly.csv, tests/
tests/          pytest (incluye un build completo sobre un bronze sintético)
legacy/         código anterior: scripts/, notebooks/, src/argos/, app/, Dockerfile
docs/           METHODOLOGY.md, METHODOLOGY_ES.md (sistema nuevo, 03-11-2026), img/ (gráficos generados), informes/, validacion/
README.md (inglés) y README_ES.md, reescritos el 03-11-2026 con cifras verificadas; LICENSE (MIT)
docker-compose.yml (solo Neo4j), pyproject.toml, uv.lock
.pre-commit-config.yaml, .github/workflows/ci.yml
```

Variables de entorno: `DATA_DIR`, `MP_TICKET`, `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`.

Layout de datos: `data/bronze/<fuente>/year=YYYY/month=MM/`, `data/silver/*.parquet`, `data/gold/*.parquet`, `data/graph/*.parquet` (analítica del grafo), `data/neo4j/` (volumen de Neo4j, se regenera) y `data/warehouse.duckdb` (catálogo de dbt: vistas sobre esos Parquet y la serie UTM).

Comandos:
- `uv run cpi ingest-bulk --start YYYY-MM --end YYYY-MM`: bronze.
- `uv run cpi fetch-utm`: actualiza `dbt/seeds/utm_monthly.csv` (fuente: mindicador.cl).
- `uv run cpi detect`: aplica las reglas de `rules/` sobre gold y escribe `data/detection/fragmentation_cases.parquet` y `fragmentation_case_orders.parquet`. Las de `rules/proveedor/` (regla ampliada: mismo proveedor, cualquier producto) van a `supplier_fragmentation_cases.parquet` y `supplier_fragmentation_case_orders.parquet`, separadas para que informes, grafo y cargas de API sigan leyendo solo la regla principal.
- `uv run cpi dossier --top N` o `--case ID`: escribe el expediente (`.json` y `.md`) en `data/dossiers/`.
- `uv run cpi fetch-quotations [--rule-version 2] [--min-score 0.6] [--limit N]`: detalle de cotizaciones de Compra Ágil (API v2) para las órdenes de los casos. `fetch-classic orders|tenders` hace lo mismo con la API clásica y `sync-compra-agil` lee el flujo de cambios.
- `uv run cpi fetch-quotations --buyer-unit CODIGO... --workers 2`: línea base, todas las cotizaciones de esas unidades de compra que terminaron en una orden (no solo las de casos).
- `uv run cpi detect-collusion`: aplica los screens de `rules/screens/` sobre `gold.fct_quotation_bids` y escribe `data/detection/collusion_*.parquet`.
- `uv run cpi report-cases [--detailed 12]`: escribe `docs/informes/casos-fragmentacion.md`. La lista principal son los casos con solicitudes idénticas publicadas el mismo día, cada una con presupuesto en 90 % del tope o más; la segunda, los de un solo oferente en todas sus cotizaciones.
- `uv run cpi review-sample` y `uv run cpi review-score`: muestra estratificada de 50 casos para revisar a mano contra sus documentos (`docs/validacion/muestra-revision.csv`, no se sobrescribe) y su resultado por estrato con intervalo de 95 % (`docs/validacion/resultado-revision.md`). Protocolo en `docs/validacion/protocolo-revision.md`. La columna `tanda` marca los 20 casos (4 por estrato) que se revisan primero. Los anexos no se pueden bajar de forma automática: la página "Ver Anexos" exige reCAPTCHA Enterprise y la API v2 responde 403 a `/v2/compra-agil/{codigo}/documentos/{id}` (probado el 14-10-2026); solo se guardan los nombres (`document_names` en `gold.fct_quotations`, 1.676 de 4.684 cotizaciones), que son casi siempre plantillas y no sirven como señal. Con Chrome sí se bajan, pero el 23-10-2026, tras unas 120 páginas "Ver Anexos" en 15 minutos (unas 8 por minuto, con iframes), el portal respondió "Hemos detectado una actividad anormal dentro del sistema" (`/Portal/403.html`). Los anexos se abren de a pocos y a ritmo humano; nunca en cola (el 02-11-2026 se bajaron 65 órdenes a una por minuto sin aviso). **Revisión completa (02-11-2026), 50 casos, veredictos propuestos por Claude y pendientes de confirmar (columna `revisor`):** probable 9/10 con agravantes, 10/10 sin explicación visible, 7/10 un oferente, 1/10 regla ampliada y 6/10 en el control. Sobre los 40 casos de la regla principal, el score ≥ 0,6 acierta 26/30 (87 %) y `is_priority` 19/20 (95 %); la muestra está sesgada a favor de las solicitudes idénticas, así que compara señales y no mide precisión poblacional.
- **Priorización (03-11-2026, `docs/validacion/priorizacion.md`):** un caso es prioritario (`is_priority` en `fragmentation_cases.parquet`) si tiene 2 o más órdenes idénticas (productos, cantidades y montos por línea) enviadas el mismo día, cada una en el 90 % del tope o más. Sale de la descarga masiva y cubre ambos topes: v2 682 casos (49 con score bajo 0,6), v1 3.902. La prioridad ordena; el score solo desempata. `cpi fetch-quotations --priority` y `cpi fetch-classic --priority` bajan esos casos con cualquier score; por defecto las cargas siguen con score ≥ 0,6. **Segunda muestra (03-11-2026, `muestra-revision-2.csv`, `cpi review-sample --design prioridad`):** 20 prioritarios y 20 no prioritarios con score ≥ 0,6, sin sesgo de estrato; prioritarios 18/20 probables (90 %), no prioritarios 15/20 (75 %). Revisada sin anexos (Chrome dejó de iniciar descargas) y con el estrato a la vista. La autora confirmó 10 de los 40 veredictos contra las fichas del portal (05 y 06-11-2026); los otros 30 siguen como propuesta. Con un corte de 75 % del tope en vez de 90 % la precisión se mantiene (92 % sobre los 80 casos etiquetados) y los prioritarios v2 pasan de 682 a 1.122; no se cambió, falta validarlo con casos nuevos.
- `uv run cpi classify` (también al final de `cpi detect`): clasificación automática de los casos de la regla principal en `data/detection/fragmentation_case_classes.parquet` (`detection/classification.py`, versión 1), con el nivel, las señales que lo justifican y la versión. Niveles: `patron_fuerte` (órdenes o solicitudes idénticas el mismo día en el tope, o texto que nombra el tope), `patron_compatible` (la misma compra repetida), `explicacion_visible` (la mitad o más de las órdenes nombran pacientes; se borra antes "ficha técnica") y `sin_evidencia_suficiente`. v2: 916, 1.650, 206 y 6.925. Contra los 80 casos revisados: fuerte 50/54 probables (93 %), compatible 8/11; 7 probables quedan sin evidencia suficiente (productos distintos del mismo pedido o compras repartidas en el tiempo). Mide coherencia con la revisión, no acierto independiente. Se vuelve a correr después de bajar cotizaciones.
- `uv run cpi report-annual`: escribe `docs/informes/compra-agil-anual.md` con la regla anual de `rules/anual/` (Directiva 35/2025: misma unidad, proveedor y clase de producto en el año calendario). `cpi detect` escribe sus casos en `annual_fragmentation_cases.parquet` y `annual_fragmentation_case_orders.parquet`, aparte de la regla principal.
- `uv run cpi report-bunching`: escribe `docs/informes/tope-compra-agil.md`, cuánto se amontonan las órdenes justo bajo el tope, por versión de la regla y por organismo, y los gráficos `docs/img/bunching-100-utm.svg` (inglés) y `.es.svg` que usan los README.
- `docker compose up -d` y `uv run cpi graph-build [--min-score 0.6]`: reconstruye el grafo de Neo4j desde gold (unos 35 segundos) y escribe `data/graph/supplier_metrics.parquet` y `case_neighborhoods.parquet`. Los expedientes leen esos Parquet, no Neo4j.
- `uv run dagster dev`: orquestación. `graph_refresh` reconstruye el grafo y los expedientes (necesita Neo4j). `daily_refresh` (07:30) no usa cuota de API; `nightly_api` (22:30) hace las llamadas de API.
- `uv run cpi build`: construye silver y gold con dbt y corre sus pruebas (unos 11 minutos sobre 2018–2026; `--select` acepta selección de dbt).

### Modelo de datos (Fase 3)

- **La clave de la orden es `ID` (`order_id`), no `Codigo`.** 144 códigos corresponden a dos órdenes distintas cada uno. Ninguna orden aparece en más de un mes.
- `silver.orders` (16.892.897) y `silver.order_lines` (45.694.036): tipadas, con nombres en inglés, una fila por orden y por línea.
- `gold.fct_purchase_orders`: una fila por orden, con `total_amount_clp`, `utm_clp` del mes de envío y `total_amount_utm`. `gold.dim_buyer_units` (7.663 unidades de compra), `gold.dim_suppliers` (249.574), `gold.agg_buyer_unit_month`.
- El tope de Compra Ágil se mide sobre el **total con impuestos**: con ese monto casi ninguna orden supera 30 UTM antes del 12-12-2024 ni 100 UTM después.
- Compra Ágil existe desde 2020. En 2018–2022 hay Microcompra (`MC`), cuyo tope legal está sin verificar y aún no tiene regla.
- Conciliación con las cifras anteriores: `docs/informes/fase-3-conciliacion.md`.

### Cifras del sistema anterior (INVÁLIDAS, no citar)

- 1.649.920 "transacciones" (son líneas de ítem, no órdenes), 1.976 organismos (son RUT, no unidades de compra), 49.020 proveedores (datos 2025).
- 2.214 casos de fragmentación y $291,7 mil millones CLP expuestos.
- Caso emblema: Regimiento N°6 "Chacabuco" → CONSTRUCTORA Y COMERCIALIZADORA MOSIL LTDA. "144 OC de $4.876.550 el 10-04-2025, origen `3365-52-COT25`".

### Diagnóstico del sistema anterior (Fase 0, 11-10-2026)

**El caso emblema era un artefacto del ETL** (verificado el 11-10-2026, ver `docs/informes/caso-emblema-3365-52-AG25.md`): es una sola OC, `3365-52-AG25`, de $5.803.094 con 144 líneas; la cotización de origen es `3365-34-COT25`. En abril 2025 la regla anterior daba 711 pares y $103,4 mil millones; sumando cada orden una vez quedan 18 pares y $2,0 mil millones.
- `legacy/src/argos/etl/cleaner.py` usaba `TotalNetoOC` (total de la orden) como monto de cada ítem; el dataset trae `totalLineaNeto` por línea.
- El grafo tenía un nodo por ítem y la detección sumaba ese total por ítem: una OC de $4.876.550 con 144 líneas se ve como 144 órdenes por $702.223.200.
- El regex `\d+-\d+-AG25` extraía el código de la OC, no el de la cotización; "1 cotización base" significaba "misma OC" y daba puntaje máximo. El código COT solo aparece como texto libre en `Descripcion/Obervaciones`.
- La "descripción" comparada era el nombre de la OC, idéntico en todos sus ítems.

Errores que el sistema nuevo no debe repetir:
- Confundir el grano: orden y línea de orden son entidades distintas.
- Montos sin convertir a pesos (existe `MontoTotalOC_PesosChilenos`).
- Umbrales distintos para la misma regla según el archivo (100 vs 1.000 UTM, `>` vs `>=`) y UTM fija en $66.000.
- Agrupar por mes sin año, y por nombre en vez de clave; identificar al comprador por RUT cuando existe `CodigoUnidadCompra`.
- Lógica de scoring copiada en notebooks; cifras publicadas que ningún script reproduce.
- Ingesta a Neo4j con `parallel: true` sobre `MERGE` compartidos y sin revisar lotes fallidos.
- Lenguaje acusatorio ("no es coincidencia", "capturado", "fraude o corrupción") y "anillos de licitación" inferidos sin datos de ofertas.
- `L1` descrita como licitación privada; es licitación pública menor a 100 UTM.

### Descarga masiva de OC (fuente de bronze)

- ZIP mensuales en `https://transparenciachc.blob.core.windows.net/oc-da/{año}-{mes}.zip` (mes sin cero a la izquierda). Disponibles desde 2018-01; cada uno pesa 50–115 MB y trae un CSV de ~800 MB.
- CSV con separador `;`, comillas dobles, saltos de línea dentro de campos y codificación **Windows-1252** (no Latin-1).
- **Cada fila es una línea de orden.** 80 columnas en 2025; las de la orden se repiten en cada línea.
- ChileCompra republica meses antiguos (los de 2025 se reemplazaron el 17-09-2026): la ingesta compara el ETag.
- Números con coma decimal. Monedas: CLP, CLF, USD, UTM, EUR; `MontoTotalOC_PesosChilenos` viene convertido.
- Comando: `uv run cpi ingest-bulk --start YYYY-MM --end YYYY-MM`. Bronze queda en `data/bronze/oc_bulk/year=YYYY/month=MM/` con `data.parquet` (todo texto) y `_extraction.json`.

---

## Hechos verificados (octubre 2026)

### Fuentes de datos

**API clásica**: `https://api.mercadopublico.cl/servicios/v1/publico/`
- Es gratuita. El ticket es personal y se pide con Clave Única, uno por persona.
- Límite de **10.000 requests diarios por ticket**. Para cargas masivas se recomienda el horario 22:00–07:00.
- Endpoints: `licitaciones.json` y `ordenesdecompra.json`, filtrables por fecha (`ddmmaaaa`), código, estado, `CodigoOrganismo` y `CodigoProveedor`. También `Empresas/BuscarProveedor?rutempresaproveedor=` y `Empresas/BuscarComprador`.
- El ticket va como query param `ticket=`.
- Si se publican datos sin modificar, hay que citar a la Dirección ChileCompra como fuente.

**API Compra Ágil v2 (beta, mayo 2026)**: `https://api2.mercadopublico.cl`
- El ticket va en el header HTTP `ticket`.
- `GET /v2/compra-agil`: listado con filtros.
  - Delta: `ttl_cambio_ms` o `cambio_desde`/`cambio_hasta` (ISO-8601).
  - `publicado_desde`/`publicado_hasta`, `estado` (con varios valores separados por coma), `region` (1–16), `id` o `q`.
  - Paginación con `tamano_pagina` (máximo 50) y `numero_pagina`. Orden con `ordenar_por`.
- `GET /v2/compra-agil/{codigo}`: detalle con `productos_solicitados[]`, `proveedores_cotizando[]` (rut, razon_social, es_emt, monto_total, productos_cotizados[] con precio_unitario), presupuesto, institución y motivos.
- Comportamiento real distinto al documentado:
  - **No existe filtro por organismo**. Hay que filtrar por `region` y después por `institucion.rut`.
  - `codigo_orden_compra` suele venir null. El indicador confiable de OC emitida es `orden_compra.id_orden_compra`.
  - El estado `oc_emitida` no se usa en la práctica.
  - Varios campos de `proveedores_cotizando` están en la raíz y no en objetos anidados.
  - Las cotizaciones completas solo están visibles desde el estado cerrada.
- Responde 429 cuando se agota la cuota diaria por día calendario, con el header `Retry-After`.
- El 11-10-2026 el detalle `/v2/compra-agil/3365-34-COT25` respondió 504 en tres intentos seguidos; más tarde el mismo día el detalle de otras 47 cotizaciones respondió sin fallas.

**Datos abiertos**: `https://datos-abiertos.chilecompra.cl/descargas`
- OC por semestre y modalidad, y licitaciones por mes, comprimidas en `.7z`.
- OCDS (`ocds-70d2nz`) con licitaciones desde 2009 y trato directo y convenio marco desde 2019. **OCDS no incluye Compra Ágil.**
- Pendiente de verificar: si el OCDS chileno publica las ofertas de todos los oferentes o solo la adjudicación.

### Marco legal

- La Ley 21.634 modificó la Ley 19.886. El **DS 661 reemplazó al DS 250**; su segunda fase rige desde el **12-12-2024**.
- Fragmentación: la prohíben la **Ley 19.886 art. 7 inc. 2** y el **DS 661 art. 16**. En probidad aplica la **Ley 18.575 art. 62 N°7** (omitir o eludir una licitación pública cuando procede).
- La licitación es la regla general. Tipologías: L1 menor a 100 UTM, LE entre 100 y 1.000 UTM, LP sobre 1.000 UTM.
- Compra Ágil:
  - Tope de **30 UTM antes del 12-12-2024** y de **100 UTM desde esa fecha**.
  - Se solicitan al menos 3 cotizaciones.
  - Si no se elige el menor precio, debe fundamentarse en la OC.
  - Por regla general se compra a Empresas de Menor Tamaño y proveedores locales.
- Colusión: es competencia de la Fiscalía Nacional Económica (DL 211) y es delito desde 2016.
- **Observatorio ChileCompra**: desde el 23-10-2025 aplica 15 reglas automáticas sobre el 100% de los procesos. Una de ellas detecta fragmentación de Compra Ágil: compras similares y cercanas en el tiempo (mismo objeto, unidad, centro de costo o proveedor) cuya suma supera 100 o 1.000 UTM.
  - Excepciones que reconoce: programación por etapas fundada, entregas parciales previstas y contingencias acreditadas.
  - El proyecto se posiciona como **complemento público, reproducible y explicable**, no como "lo que no existe".

---

## Arquitectura objetivo

```
Fuentes (descargas masivas, API clásica, API Compra Ágil v2)
  → bronze: Parquet crudo e inmutable, con metadatos de extracción
  → silver: Parquet tipado y validado, con entidades normalizadas
  → gold: modelos dbt (hechos de compra, cotizaciones, agregados por organismo/mes/rubro)
  → detección: reglas YAML versionadas + screens estadísticos + señales de clasificación
  → grafo: Neo4j, alimentado desde gold, solo para análisis relacional
  → exposición: expedientes por caso + sitio estático + metodología
```

| Pieza | Herramienta | Por qué |
|---|---|---|
| Almacenamiento analítico | Parquet + DuckDB | Columnar, local, sin servidor; agregaciones y ventanas mucho más simples que en Cypher. |
| Transformaciones | dbt-core + dbt-duckdb | Linaje, tests y documentación generados automáticamente. |
| Orquestación | Dagster OSS | Modelo de assets con linaje visual; encaja con el requisito de trazabilidad. |
| Calidad de datos | tests de dbt + Pandera/Pydantic | Valida las respuestas de la API, cuyo comportamiento real difiere de la documentación. |
| Ingesta | httpx + tenacity | Reintentos, manejo de 429, control de cuota y estado del último `cambio_desde`. |
| Grafo | Neo4j 5 Community + GDS | Comunidades de co-cotización, caminos entre empresas, centralidad y vecindario de cada caso. |
| Similitud de texto | sentence-transformers multilingüe (local) | Detecta "mismo objeto" aunque la redacción sea distinta. |
| Clasificación de decisiones | Jev (TypeSafe AI), opcional y enchufable | Ver más abajo. |
| Exposición | Por decidir en la Fase 10 | Primero se ordenan los hallazgos. Los expedientes por caso son el producto base; app o sitio estático se evalúan al final. |
| Documentación | MkDocs Material | Metodología publicada. |
| Calidad de código | ruff, mypy, pytest, pre-commit, GitHub Actions | CI básica y verificable. |

### Reglas versionadas

Cada regla vive en `rules/*.yaml` con:
- `id`, `version`, `vigente_desde`, `vigente_hasta`
- `norma` (ley y artículo)
- `umbral_utm`, parámetros y atenuantes
- `descripcion`

Las reglas se evalúan según la **fecha de la compra**. Los montos en CLP se convierten con la **UTM del mes de la orden**, y la serie de UTM se guarda como dato versionado con su fuente.

### Expediente por caso

Cada caso genera un expediente (JSON y página) con:
- las órdenes involucradas, con enlaces a Mercado Público;
- la regla y versión que lo activó, y la norma vigente;
- las señales y su peso en el score;
- los atenuantes revisados;
- el vecindario en el grafo;
- las decisiones de modelo con su versión y prompt;
- la advertencia metodológica.

### Jev (opcional)

- Es un modelo de decisión: devuelve probabilidades calibradas sobre opciones cerradas y no genera texto. Cuesta USD 0,042 por millón de tokens de entrada. La versión actual es `jev-1.13.0`, con contexto de 32k.
- Usos en este proyecto:
  - "¿Es el mismo requerimiento?" entre pares de descripciones.
  - Si `motivo_seleccion` es una justificación sustantiva o un texto de relleno.
  - Si un texto acredita una excepción del Observatorio.
  - Normalizar rubros a una lista cerrada.
- No sirve para extraer texto de PDFs.
- Las cifras de rendimiento son declaradas por el proveedor y no hay paper reproducible. **Antes de usarlo en el score** hay que validarlo contra un set etiquetado a mano (200–300 pares) y medir precisión y calibración.
- Siempre debe existir una regla determinística como base. Jev entra como una señal ponderada, detrás de una interfaz que permita cambiar de proveedor.
- Cada decisión guarda modelo, versión, prompt, opciones y probabilidad.

---

## Plan por fases

### Fase 0 — Diagnóstico ✅
Hecho el 11-10-2026. Resumen en "Estado actual".

### Fase 1 — Esqueleto y herramientas ✅
Paquete `cl_procurement_integrity`, settings, ruff, mypy estricto, pytest, pre-commit y GitHub Actions. Código anterior movido a `legacy/`.

### Fase 2 — Bronze en Parquet y verificación del caso emblema ✅
Ingesta masiva a Parquet con metadatos de extracción (`ingest/bulk.py`, comando `cpi ingest-bulk`) y caso emblema verificado y descartado. Backfill completo el 11-10-2026: 106 meses (2018-01 a 2026-10), 45.694.682 líneas, 16.892.753 órdenes, 5,7 GB; cada partición coincide con su `_extraction.json`. Pendiente menor: consultar la cotización `3365-34-COT25` en la API v2.

Perfil de bronze (11-10-2026), a considerar en silver:
- Esquema: 79 columnas hasta 2024-10 (sin `CodigoProyectoPlanAnualCompras`; antes de 2020-10 trae `idPlanDeCompra` en vez de `Codigo_ConvenioMarco`), 80 desde 2024-11.
- Fechas siempre `AAAA-MM-DD`; el nulo se escribe `NA` (1,66 M de líneas sin `FechaAceptacion`).
- Montos: coma decimal y notación científica en números redondos (`3e+05`); hay 35 líneas con monto negativo en 2025.
- 144 valores de `Codigo` corresponden a dos órdenes distintas (distinto `ID`); 312 `IDItem` están copiados dentro de su orden (651 filas idénticas) y 307 órdenes vienen sin ítems.
- Compra Ágil (`AG`) existe desde 2020; `MC` (microcompra) de 2018 a 2022; `TD` desde 2024. Monedas: CLP 96,7 %, USD, CLF, UTM, EUR.

### Fase 3 — Silver y gold (DuckDB + dbt) ✅
Hecho el 11-10-2026: proyecto dbt, serie UTM versionada, `cpi build` y conciliación. Lo que sigue describe el alcance original.
- Silver tipado: orden y línea de orden como tablas separadas, montos en CLP, claves de comprador por unidad de compra.
- Modelos dbt para gold, con tests: unicidad, no nulos, montos positivos, fechas válidas y cuadratura líneas vs total de la orden.
- Serie UTM versionada con su fuente.
- **Terminado cuando**: gold se construye con un comando y las diferencias contra las cifras del sistema anterior quedan explicadas.

### Fase 4 — Reglas versionadas y expedientes ✅
Hecho el 11-10-2026. Regla `fragmentacion_compra_agil` v1 (30 UTM) y v2 (100 UTM): misma unidad de compra, proveedor y producto principal, órdenes a 7 días o menos, ninguna sobre el tope y suma sobre el tope. Resultado: 48.460 casos con v1 y 9.697 con v2; 938 casos v2 con score ≥ 0,6. Informe en `docs/informes/fase-4-fragmentacion.md`. Pendientes que quedan abiertos:
- Los atenuantes del Observatorio no se pueden evaluar con la descarga masiva: todos los expedientes los llevan como "pendiente de verificación documental".
- La cita del DS 250 en la v1 se contrastó el 14-10-2026 con el texto reproducido en iura.cl (fuente BCN, no el sitio de la BCN directamente): art. 13 prohíbe fragmentar para variar el procedimiento y art. 10 bis fija la Compra Ágil en 30 UTM o menos (DS 821, publicado el 21-01-2020; la primera orden `AG` de los datos es del 21-02-2020).
- Pesos del score sin calibrar. El informe de casos los contrasta con las solicitudes idénticas: `montos_identicos` (peso 0,15) es la señal que mejor acompaña al patrón (separación 0,70); `exceso_sobre_umbral` y `cantidad_ordenes` van levemente en contra (0,41). No se cambiaron los pesos: hacerlo cambia qué casos superan 0,6 y exige bajar más cotizaciones. Los expedientes se generan a pedido, no para los 58.157 casos.
- Microcompra sin regla, por decisión: su tope era de 10 UTM o menos (ChileCompra, vigente desde el 20-07-2018) y el 99,7 % de las órdenes `MC` de 2018–2019 lo cumple, pero el artículo del DS 250 que la sustentaba no está verificado y agregarla mezclaría otra modalidad en el grafo y los informes. Decisiones de modelo vacías hasta la Fase 8.

Alcance original:
- Reglas en `rules/*.yaml` con vigencia temporal: 30 UTM antes y 100 UTM después del 12-12-2024.
- Atenuantes alineados con las excepciones del Observatorio.
- Expediente por caso.
- **Terminado cuando**: cada caso tiene un expediente completo y trazable.

### Fase 5 — Ingesta incremental y orquestación ✅
Hecho el 11-10-2026: clientes de ambas API con presupuesto diario persistido (`data/state/api_quota.json`, 9.000 por API y día), bloqueo de cargas masivas fuera de 22:00–07:00 (hasta 50 peticiones se permiten de día), respuestas crudas en `data/bronze/<fuente>/fetched=AAAA-MM-DD/` (solo se agregan; silver toma la última por clave), modelos dbt `quotations`, `quotation_bids` y `fct_quotations`, cotizaciones dentro del expediente y assets de Dagster. Una carga masiva que parte de noche se detiene sola cuando cierra la ventana.

Carga de las cotizaciones de los casos v2 con score ≥ 0,6 (11 al 13-10-2026): 5.114 códigos pedidos, 4.596 con datos, 519 inexistentes (404) y 5 pendientes por 504. De los 938 casos, 604 tienen todas sus cotizaciones; en 145 de ellos cotizó un solo proveedor en todas, en 426 todos los presupuestos están en 90 UTM o más, y en 106 ocurren ambas cosas. De las 4.596 cotizaciones, 2.453 recibieron una sola oferta. Son indicios que requieren verificación documental.

**Hallazgo principal (14-10-2026): compras que nacen divididas.** De los 637 casos con alguna cotización consultada, en 341 la unidad publicó el mismo día dos o más cotizaciones que piden exactamente lo mismo (mismos productos, cantidades y unidades), cada una con presupuesto en 90 UTM o más; en 246 de ellos hubo más de un oferente y en 155 fueron tres o más solicitudes idénticas. Son 1.165 cotizaciones con presupuestos por 115.478 UTM. Se excluyen las que piden una unidad de cada producto (listas de precios). Concentración: Universidad de Chile 228, Hospital de La Florida 49, San Juan de Dios 16, Villarrica 9. En La Florida el texto de varias cotizaciones dice "si el monto supera las 100 UTM cotizar a 1$ adjuntando cotización". Para esto `gold.fct_quotations` trae `request_key`, `request_summary`, `unit_quantities_only` y `mentions_cap`.

**Período anterior, tope de 30 UTM (14-10-2026):** sin cotizaciones, el informe usa el equivalente con órdenes: órdenes idénticas (mismos productos, cantidades y montos por línea) enviadas el mismo día, cada una de 27 UTM o más. Lo cumplen 3.901 de los 48.460 casos de la v1 (11.646 órdenes, 334.669 UTM), de 160 casos en 2020 a 1.558 en 2024. En 2025–2026, donde hay cotizaciones, el 66 % de los casos con órdenes idénticas tiene también solicitudes idénticas y el criterio encuentra el 83 % de ellos.

**Lecturas y validación externa (14-10-2026):** el informe de casos clasifica los 341 con solicitudes idénticas según el texto de sus órdenes y las otras compras de la unidad: 183 con agravantes (texto que nombra el tope, el mismo producto comprado por licitación, convenio marco o compra coordinada a 365 días, o suma sobre 1.000 UTM), 151 sin explicación visible y 7 con explicación visible (la mitad o más de sus órdenes menciona pacientes). `docs/informes/validacion-externa.md` (investigación manual, no se regenera): la Directiva 35/2025 de ChileCompra pide licitar si la suma anual de un rubro supera 100 UTM; el panel del Observatorio usa un criterio casi igual al de la regla y el 72 % de los organismos que respondieron aceptó sus alertas total o parcialmente; un proveedor que coincide con el caso del Sótero del Río confirmado por la Contraloría aparece en la regla, pero con score bajo 0,6 porque reparte la fragmentación entre productos.

**Casos del Observatorio (14-10-2026):** de los 337 informes publicados por el Observatorio, ocho catalogan compras ágiles concretas como posible fragmentación; sus códigos están en `docs/validacion/observatorio-fragmentacion.csv`. Ninguno queda en las listas priorizadas del informe de casos: el Observatorio junta compras al mismo proveedor de productos distintos del mismo rubro o separadas por más de 7 días, y la regla exige mismo producto y 7 días. La ampliación más respaldada es una regla por unidad, proveedor y rubro.

**Regla ampliada (14-10-2026):** `fragmentacion_compra_agil_proveedor` v1 y v2 (`rules/proveedor/`): misma unidad y proveedor, cualquier producto, 7 días. Marca 112.710 casos con el tope de 30 UTM y 20.771 con el de 100. De las 271 órdenes que el Observatorio catalogó (`docs/validacion/observatorio-fragmentacion.csv`), la regla principal pone 186 en algún caso y la ampliada 227; quedan fuera las separadas por más de 7 días (CONAF) y las compras ágiles junto a otro procedimiento. Sirve para cobertura, no para priorizar: su score (las señales de la regla principal) deja bajo 0,6 casi todo lo catalogado. Se probaron ventanas de 14 y 30 días: no capturan ningún caso etiquetado más y agregan casos.

**Regla anual, Directiva 35/2025 (23-10-2026):** `fragmentacion_compra_agil_anual` v1 (`rules/anual/`, vigente desde el 22-12-2025): misma unidad y proveedor, misma clase de producto (`category_code` de cada línea; la directiva no dice el nivel), año calendario, al menos 3 órdenes en 3 meses y suma sobre 100 UTM. Cada orden aporta a cada rubro la parte de su total que suman sus líneas de ese rubro. En 2026 (datos hasta el 09-10) marca 5.524 casos; 559 son priorizados porque la mitad o más de sus órdenes están en el 90 % del tope, y 165 de ellos comparten órdenes con la regla principal. Encabezan hospitales que compran todos los meses al mismo laboratorio (Medtronic, Fresenius, Alcon, Novartis): muchos son de proveedor único, lo que no los explica, porque la vía sería trato directo fundado. El criterio literal de la directiva (unidad y rubro, cualquier proveedor) pasa las 100 UTM en el 50 % del gasto de Compra Ágil por clase de producto y en el 80 % por rubro de primer nivel: sirve para dimensionar, no para priorizar. Contra la tanda 1 de la revisión no discrimina: los casos explicados y los probables tienen casos anuales casi por igual.

**Amontonamiento bajo el tope (14-10-2026):** con el tope de 100 UTM hay 29.923 órdenes entre 95 y 100 UTM, 2,1 veces lo que indican las cuatro bandas anteriores. Bajo las 30 UTM la razón era 2,2 mientras ese fue el tope y bajó a 1,0 después del 12-12-2024. El 17 % de esas órdenes pertenece a algún caso.
 Un solo oferente es lo común en esta muestra (53 % de las cotizaciones consultadas), así que el informe compara cada caso con las otras cotizaciones de su organismo: 68 de los 106 casos fuertes están en organismos donde eso pasa en la mitad o más de las cotizaciones, 23 donde pasa en menos de la mitad y 15 no tienen referencia suficiente. El 12-10-2026 se hicieron 349 peticiones entre las 09:00 y las 12:00, fuera de la ventana, porque el equipo se suspendió de noche y la carga siguió al despertar; por eso existe el corte por horario.

Comportamiento real de las API observado el 11-10-2026:
- Listado v2: responde 504 con ventanas de `cambio_desde`/`cambio_hasta` de una hora; con 10 minutos funciona (la ingesta reduce la ventana ante un 504). `tamano_pagina` debe estar entre 10 y 50. El filtro `q` se ignora.
- Detalle v2: `id_orden_compra` es el `ID` de la orden en la descarga masiva, pero puede apuntar a una orden que no está en ella (cotización `2102-43-COT25`). `codigo_empresa` coincide con `CodigoProveedor` aunque la razón social difiera.
- **La API v2 no tiene las cotizaciones de 2024**: los 516 códigos `COT24` consultados respondieron 404 y ninguno trajo datos. También 3 códigos `COT25`.
- El detalle tarda unos 7 segundos por petición: una carga secuencial baja unas 8 cotizaciones por minuto.
- API clásica: devolvió un 429 aislado entre dos peticiones normales, sin `Retry-After`. Un 429 solo se trata como cuota diaria agotada si pide esperar más de 5 minutos.
- El ticket de la API clásica va en la URL: los errores se reportan solo con la ruta.

Alcance original:
- Delta diario de Compra Ágil vía API v2 (`cambio_desde`), respetando cuotas y 429.
- Detalle de OC y licitaciones vía API clásica.
- Todo como assets de Dagster.
- **Terminado cuando**: una corrida diaria es idempotente y se reanuda sin duplicar datos.

### Fase 6 — Grafo enfocado ✅
Hecho el 13-10-2026. Informe en `docs/informes/fase-6-grafo.md`.
- Grafo enfocado, no una copia de la bodega: casos con score ≥ 0,6 (6.424), sus órdenes (37.900), las cotizaciones consultadas (4.596), 1.750 proveedores y 629 unidades de compra. Nombres en inglés como en gold: `Case`, `Order`, `Quotation`, `Supplier`, `BuyerUnit`; relaciones `ISSUED`, `AWARDED_TO`, `INCLUDES`, `BID_ON`, `FROM_QUOTATION`, `REQUESTED` y la derivada `CO_BID`.
- La carga borra y recarga todo, en lotes secuenciales, y falla si lo que queda en Neo4j no coincide con lo extraído.
- Comunidades de co-cotización (Leiden) y PageRank con GDS 2.6.9, reproducibles entre reconstrucciones: la red se proyecta ordenada por código, con semilla fija y un hilo.
- Resultado: 612 de 636 proveedores coincidieron con otro; 28 comunidades de dos o más. En 4.672 casos la misma unidad y proveedor tienen al menos otro caso.
- Neo4j 5.15 Community en Docker, puertos solo en localhost. `NEO4J_PASSWORD` es obligatorio en `.env`.
- Límite principal: las cotizaciones son solo las de casos ya marcados, así que las comunidades y los "proveedores que nunca ganan" (33 con 20 o más cotizaciones) no se pueden interpretar sin líneas base. Eso es trabajo de la Fase 7 y exige cotizaciones de procesos que no son casos.

Alcance original:
- Neo4j alimentado desde gold, incluyendo cotizaciones (proveedor —COTIZÓ→ proceso).
- PageRank y detección de comunidades.
- **Terminado cuando**: el grafo se reconstruye completo desde gold con un solo comando.

### Fase 7 — Módulo de colusión
**En pausa desde el 13-10-2026**: se decidió centrar el proyecto en fragmentación y dejar la colusión para después. No retomar ni lanzar cargas de línea base sin que se pida.
- Línea base prevista: las 5 unidades de compra con más casos (`1796`, `6122`, `2545`, `777304`, `812030`; tres hospitales de Santiago), 21.189 cotizaciones. La carga se detuvo con 18.446 pendientes; lo bajado queda en bronze.
- Hechos: `gold.fct_quotation_bids` (una fila por proveedor y cotización), definiciones en `rules/screens/colusion-compra-agil-v1.yaml`, `detection/collusion.py` con cuatro screens (cotizaciones de relleno, rotación de ganadores, ofertas cercanas, menor precio no elegido), líneas base por rubro y tests sintéticos.
- Señal disponible sin API (medida el 23-10-2026): cuando el comprador no elige la cotización más barata, Mercado Público agrega a la descripción de la orden "Justificación selección de cotización menos económica: …". Está en el 15 % de las órdenes `AG` de 2025 y 2026 (desde fines de 2024); en el 9,5 % la justificación viene vacía o es la opción genérica ("cumplen de mejor manera con los requisitos técnicos"). No sirve para fragmentación (aparece en el 6 % de las órdenes de casos, que suelen tener un solo oferente), pero cubre a toda la población y no depende de comparar montos: reemplaza al screen "menor precio no elegido" al retomar. La descripción viene cortada cerca de 1.000 caracteres en el 2 % de las órdenes.
- Pendiente al retomar: terminar la carga, comparar ofertas por producto y no por total (los proveedores pueden cotizar solo parte de los productos, así que "menor precio no elegido" hoy sobrecuenta), reparto por organismo o territorio (no es interpretable con tres hospitales de una región), comunidades de co-cotización sobre la línea base, informe y expedientes.
- El 13-10-2026 la API v2 respondió lento también de a una petición (17 a 30 segundos, con 504 frecuentes), así que el paralelismo no era la causa.
- Un proceso lanzado en segundo plano desde un script ignora SIGINT: la carga se detiene con SIGTERM, que escribe lo ya bajado.
- Screens:
  - cotizaciones de relleno;
  - rotación de ganadores;
  - comunidades de co-cotización;
  - dispersión y distancias entre ofertas;
  - reparto de mercado por territorio u organismo;
  - incumplimiento de la regla de menor precio.
- Líneas base por rubro y región para controlar falsos positivos en mercados pequeños.
- **Terminado cuando**: cada screen está documentado y tiene tests con casos sintéticos.

### Fase 8 — Similitud y Jev (opcional)
- Embeddings locales para "mismo objeto".
- Set etiquetado a mano.
- Evaluar Jev contra ese set antes de integrarlo.
- **Terminado cuando**: hay un informe de evaluación y una decisión documentada de integrarlo o descartarlo.

### Fase 9 — Detección estadística adicional
- Bunching bajo 100 y 1.000 UTM por organismo.
- Fragmentación entre modalidades vía OCDS.
- Cruce con el Plan Anual de Compras.
- **Terminado cuando**: los resultados se integran al score con peso documentado.

### Fase 10 — Hallazgos, documentación y exposición
- Reescribir README y METHODOLOGY en ambos idiomas con cifras verificadas:
  - marco legal correcto (DS 661 art. 16, Ley 19.886 art. 7 inc. 2, Ley 18.575 art. 62 N°7);
  - posicionamiento como complemento del Observatorio;
  - 1.000 UTM como cambio de tipología, no como único caso de licitación.
- Metodología en MkDocs. README con una sección "Decisiones de diseño en 2 minutos".
- Recién aquí decidir cómo exponer: app, sitio estático o solo expedientes.
- Borrar `legacy/`. Renombre del repo en GitHub, previa confirmación.
- **Terminado cuando**: la documentación está publicada y el README revisado.

---

## Advertencia metodológica (usar textual en README y expedientes)

Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.
