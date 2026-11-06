# Validación externa: qué dicen ChileCompra y la Contraloría

Fecha: 14-10-2026. Investigación manual en fuentes públicas: a diferencia de los otros informes, no se regenera con un comando. Las cifras de nuestros datos sí se reproducen con las consultas indicadas.

> Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.

El objetivo era contrastar los casos del proyecto con algo independiente del patrón que los marcó: criterios oficiales, alertas del Observatorio e investigaciones de la Contraloría.

## 1. El criterio oficial es más amplio que el de la regla

La [Directiva de Contratación Pública N° 35/2025](https://www.chilecompra.cl/wp-content/uploads/2025/12/563BRes-Directiva35CompraAgil.pdf) de ChileCompra (Res. Exenta 563-B, 22-12-2025), sobre el uso de Compra Ágil, dice:

- Que, según el art. 16 del DS 661, no se debe "dividir la adquisición de bienes o servicios de una misma especie en varias compras menores separadas en el tiempo" para eludir la licitación, y que no se debe "disminuir la cuantía del proceso para encuadrarlo en la modalidad de Compra Ágil".
- Que el mecanismo de compra se decide sobre "una estimación del monto total de las necesidades del año y no en requerimientos aislados": "si la suma de los requerimientos anuales de un mismo rubro supera las 100 UTM, corresponde realizar una licitación pública y no múltiples compras ágiles".

La regla del proyecto es más estricta que ese criterio: exige mismo proveedor, mismo producto principal y órdenes a 7 días o menos. Todo caso de la regla cumple además el criterio anual de la directiva, pero hay fragmentación según la directiva que la regla no ve (proveedores distintos, productos del mismo rubro, plazos más largos).

## 2. El Observatorio usa un criterio parecido, y la mayoría de los organismos lo acepta

El [panel de fragmentación en Compra Ágil](https://www.chilecompra.cl/2026/05/nuevo-panel-del-observatorio-levanta-alertas-por-casi-40-mil-millones-en-fragmentacion-en-compra-agil/) del Observatorio ChileCompra (publicado en mayo de 2026) marca dos o más órdenes por el mismo bien o servicio (código ONU idéntico), del mismo organismo o unidad de compra, en menos de 7 o 30 días, cuya suma supera los límites del procedimiento. Es esencialmente el mismo criterio que la regla del proyecto.

Entre el 13-10-2025 y el 7-5-2026 emitió más de 2.600 alertas a 454 organismos, por más de $39.589 millones. De las 1.088 que tuvieron respuesta, 605 organismos aceptaron la corrección, 176 la aceptaron en parte y 307 la rechazaron.

Es la mejor referencia externa disponible sobre qué tan seguido un patrón así corresponde a una compra que debió agregarse: **el 72 % de los organismos que respondieron aceptó la alerta total o parcialmente**. No es la precisión de este proyecto (otro criterio exacto, otro período, y aceptar una corrección no es reconocer una infracción), pero sitúa el orden de magnitud.

## 3. Un caso confirmado por la Contraloría: Sótero del Río, 2024

El [Informe N° 1465 del Observatorio](https://www.chilecompra.cl/2025/06/investigacion-del-observatorio-revela-modificacion-indebida-de-montos-y-cantidades-en-procesos-de-compra-agil/) (junio de 2025) analizó 21 órdenes de Compra Ágil del Complejo Asistencial Dr. Sótero del Río a un proveedor que desde abril de 2024 solo le vendió a ese hospital. La Contraloría (oficio E48689/2025) calificó lo ocurrido como "un fraccionamiento prohibido" por superar el tope de 30 UTM, y la Contraloría Regional Metropolitana instruyó un procedimiento disciplinario. También hubo cantidades modificadas después de seleccionar al proveedor y precios distintos de los ofertados.

La nota no nombra al proveedor. En nuestros datos hay uno que coincide con la descripción (código de proveedor `1895203`): 29 órdenes desde el 15-04-2024, todas al Sótero del Río, 21 de ellas de Compra Ágil entre abril y septiembre de 2024. La coincidencia es una inferencia a partir de la descripción, no una identificación del informe.

La regla del proyecto sí lo marca, pero bajo:

| Caso | Versión | Score | Órdenes | UTM | Fechas | Producto principal |
|---|---|---|---|---|---|---|
| `FRAG-088F28152678` | 1 | 0,32 | 2 | 57 | 17 al 20-05-2024 | Batas de aislamiento |
| `FRAG-7A7C11551C1D` | 1 | 0,57 | 2 | 58 | 15-07-2024 | Escritorios |
| `FRAG-77265C56D116` | 2 | 0,45 | 3 | 257 | 6 al 7-01-2025 | Gorras |
| `FRAG-3119466678C6` | 2 | 0,43 | 3 | 220 | 16-01-2025 | Gorras |

Ninguno supera el score de 0,6, así que ninguno está en los informes de casos. La lección es concreta: cuando la fragmentación se reparte entre productos distintos al mismo proveedor, la regla ve solo pares sueltos y el score los deja abajo. Un criterio por proveedor y unidad (sin exigir el mismo producto) lo habría priorizado.

## 4. Compras ágiles que el Observatorio catalogó como posible fragmentación

El Observatorio publica sus [informes](https://www.chilecompra.cl/informes-observatorio-de-compras-publicas/) en PDF. Se descargaron los 337 disponibles el 14-10-2026 (uno por segundo, desde el sitio de ChileCompra, sin usar la API) y se buscó en su texto "fragmentación" o "fraccionamiento". Lo mencionan 18; ocho señalan como posible fragmentación compras ágiles concretas, con sus códigos. Esos códigos quedaron en `docs/validacion/observatorio-fragmentacion.csv` (509 filas: informe, organismo, código de orden o cotización y enlace al PDF), para medir la regla contra ellos.

Ninguno es una infracción acreditada: el Observatorio los deriva a la Contraloría como "posible fragmentación". Pero es un tercero que, con criterio propio, los consideró sospechosos.

| Informe | Organismo | Órdenes en los datos | En algún caso de la regla | En un caso de score ≥ 0,6 | Por qué la regla no lo prioriza |
|---|---|---|---|---|---|
| 0305 | Hospital de Puerto Montt | 31 | 12 | 0 | Pares de dos órdenes: score entre 0,37 y 0,56. Las de cerraduras (mismo día, proveedor y monto) tienen 84,8 UTM cada una, bajo el 90 % del tope |
| 0289 | Carabineros | 192 | 154 | 3 casos | Muchas órdenes chicas; el informe trata de eludir la Gran Compra (1.000 UTM) |
| 1376 | Sótero del Río (2021–2023) | 41 | 20 | 1 caso | 100 órdenes en tres años a un mismo proveedor, de productos variados |
| 0431 | Hospital San José de Maipo | 2 | 0 | 0 | Mismo día y proveedor, productos distintos (sábanas y jabón) |
| 0455 | Corporación Municipal de Colina | 2 | 0 | 0 | Mismo proveedor, 3 días de diferencia, productos distintos (álbumes y láminas de dibujo) |
| 0067 | CONAF | 2 | 0 | 0 | Mismo proveedor y producto, pero 46 días entre las órdenes |
| 0382 | Carabineros | 1 | 0 | 0 | Compra Ágil junto a una licitación por lo mismo: otro mecanismo |
| 0378 | Municipalidad de Lota | 0 | 0 | 0 | Las órdenes no nombran esas cotizaciones |

Ninguno de estos casos está en las listas de solicitudes idénticas ni de órdenes idénticas.

Lo que esto enseña:

- **Las listas del proyecto son estrechas.** Exigen mismo producto, 7 días o menos, montos pegados al tope y, en la lista principal, solicitudes idénticas. Lo que marcan es un patrón muy específico, pero dejan fuera la mayoría de lo que el Observatorio considera sospechoso.
- **El Observatorio junta por proveedor y rubro, no por producto.** Sábanas con jabón, álbumes con láminas: compras de un mismo rubro al mismo proveedor, cercanas en el tiempo, cuya suma pasa el tope. Es el criterio de la Directiva 35.
- **El score de 0,6 deja fuera pares claros.** Dos órdenes idénticas el mismo día suman poco en las señales de cantidad y exceso sobre el tope.
- Estos casos no permiten medir la precisión de las listas (son todos positivos), solo su cobertura.

A partir de esto se agregó la regla ampliada `fragmentacion_compra_agil_proveedor` (misma unidad y proveedor, cualquier producto, 7 días). De las 271 órdenes catalogadas que están en los datos, la regla principal pone 186 en algún caso y la ampliada 227; el detalle se regenera en la sección 10 de `docs/informes/casos-fragmentacion.md`.

## 5. Lo que no se pudo contrastar

- **Complejo Asistencial Dr. Víctor Ríos Ruiz**: la Contraloría Regional del Biobío [investigó fragmentación](https://www.chilecompra.cl/2025/08/contraloria-regional-instruye-investigacion-sumaria-en-el-complejo-asistencial-dr-victor-rios-ruiz/) en 2025, pero en un servicio de logística contratado por licitación y luego por trato directo, no por Compra Ágil. Queda fuera del alcance de la regla.
- **Hospital Clínico de la Universidad de Chile**: la universidad [publica sus auditorías de la Contraloría](https://uchile.cl/presentacion/informacion-publica/auditorias-contraloria-general-de-la-republica); no se encontró ninguna sobre fragmentación en Compra Ágil en el período de los casos. Su manual de adquisiciones prohíbe expresamente fragmentar en Compra Ágil.
- **Hospital de La Florida**: una auditoría interna de 2026 señaló posible fragmentación en contratos directos de un proyecto informático, otra modalidad. En septiembre de 2026 el municipio [pidió a la Contraloría auditar el hospital](https://www.biobiochile.cl/noticias/nacional/region-metropolitana/2026/09/25/alcalde-reyes-pide-a-contraloria-auditar-hospital-en-la-florida-tras-perdida-de-toneladas-de-insumos.shtml) por insumos vencidos; no hay informe publicado.

## 6. Qué cambia esto

- El criterio del proyecto coincide con el del Observatorio y es más estricto que el de la Directiva 35. Lo que marca es fragmentación en el sentido en que ChileCompra la entiende.
- La única referencia externa de precisión es la del Observatorio: cerca de tres de cada cuatro organismos que respondieron aceptaron, total o parcialmente, la alerta.
- El caso confirmado del Sótero del Río muestra un límite de cobertura, no de precisión: la regla lo ve, pero con un score que no lo prioriza.
- Contra los casos que el Observatorio catalogó, la cobertura de las listas priorizadas es baja: el criterio por proveedor y rubro que usa el Observatorio es la ampliación más respaldada.
- Para medir la precisión propia del proyecto sigue haciendo falta revisar una muestra de casos contra sus documentos.

Consultas sobre nuestros datos usadas en la sección 3: proveedores con más del 85 % de sus órdenes al Sótero del Río y entre 12 y 40 órdenes `AG` entre abril y septiembre de 2024 (`gold.fct_purchase_orders` con `gold.dim_buyer_units`), y los casos de ese proveedor en `data/detection/fragmentation_cases.parquet`.
