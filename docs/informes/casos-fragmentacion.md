# Casos de fragmentación en Compra Ágil: los patrones más fuertes

Regla `fragmentacion_compra_agil` versión 2 (tope de 100 UTM). Fuente de los datos: Dirección ChileCompra.

> Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.

Se reproduce con `uv run cpi report-cases`. El expediente completo de cualquier caso se genera con `uv run cpi dossier --case <ID>`.

## 1. Resumen

El patrón más claro que muestran los datos es la compra que nace dividida: la unidad publica el mismo día varias cotizaciones que piden exactamente lo mismo, cada una con presupuesto a la medida del tope, y todas terminan en órdenes al mismo proveedor. Ninguno de estos casos está confirmado: lo que sigue ordena qué revisar primero en los documentos.

| Paso | Casos |
|---|---|
| Score de 0,6 o más | 938 |
| Prioritarios: órdenes idénticas enviadas el mismo día, cada una en el tope, con cualquier score | 682 |
| De ellos, con score bajo 0,6 (sección 8) | 49 |
| Con al menos una cotización consultada | 637 |
| **Con solicitudes idénticas publicadas el mismo día, cada una en el tope** | **341** |
| De ellos, con más de un oferente en alguna de esas cotizaciones | 246 |
| De ellos, con tres o más solicitudes idénticas el mismo día | 156 |
| De ellos, con texto que nombra el tope de 100 UTM | 72 |

Esos 341 casos reúnen 1.167 cotizaciones idénticas a otra del mismo día, con presupuestos que suman 115.676 UTM. Contando todas sus órdenes, suman 2.131 órdenes por $11.570 millones (166.367 UTM).

Clasificación automática de todos los casos de la regla (`fragmentation_case_classes.parquet`, `uv run cpi classify`; contraste con la revisión manual en `docs/validacion/priorizacion.md`):

| Nivel | Casos |
|---|---|
| Patrón fuerte | 916 |
| Patrón compatible | 1.650 |
| Explicación visible | 206 |
| Sin evidencia suficiente | 6.925 |

Cómo se leen esos casos con el texto de sus órdenes y las demás compras de la unidad (sección 2):

| Lectura | Casos |
|---|---|
| Con agravantes | 184 |
| Sin explicación visible | 151 |
| Explicación visible | 6 |

Una segunda lectura, más débil, mira cuántos proveedores cotizaron:

| Paso | Casos |
|---|---|
| Con la cotización de todas sus órdenes consultada | 606 |
| De ellos, un solo proveedor cotizó en todas | 145 |
| De ellos, todos los presupuestos en 90 UTM o más | 428 |
| Ambas cosas (un solo oferente y presupuesto en el tope) | 106 |
| De ellos, además con solicitudes idénticas el mismo día | 71 |

## 2. Qué se busca

La regla marca series de órdenes de la misma unidad de compra, al mismo proveedor y por el mismo producto principal, a 7 días o menos una de otra, ninguna sobre el tope y cuya suma lo supera. Eso solo dice que la compra se hizo en partes.

### Solicitudes idénticas el mismo día

Un caso entra en la lista principal cuando, entre las cotizaciones de sus órdenes, hay dos o más que:

- piden los mismos productos, en las mismas cantidades y unidades;
- se publicaron el mismo día;
- tienen cada una un presupuesto de 90 UTM o más.

Es decir, al momento de publicar, la unidad ya conocía la necesidad completa y la pidió en partes del tamaño del tope. Que haya habido uno o varios oferentes no cambia esa lectura: la norma prohíbe dividir la compra para eludir el procedimiento que corresponde, no depende de cuántos cotizaron. Cuando hubo varios oferentes, además, la explicación de proveedor único no aplica.

ChileCompra lo dice en términos más amplios: "si la suma de los requerimientos anuales de un mismo rubro supera las 100 UTM, corresponde realizar una licitación pública y no múltiples compras ágiles" (Directiva N° 35/2025). Contraste con el Observatorio y la Contraloría: `docs/informes/validacion-externa.md`.

Quedan fuera las cotizaciones que piden una unidad de cada producto: funcionan como lista de precios y dos iguales pueden corresponder a compras distintas.

Lo que la lista no puede descartar son las explicaciones legítimas: compra por paciente o por pabellón, programación por etapas, entregas parciales o una contingencia. Tampoco dice qué procedimiento correspondía: eso depende del monto total y de si existía convenio marco o contrato vigente.

### Qué refuerza o debilita cada caso

Sin abrir documentos, dos fuentes ayudan a leer cada caso: el texto libre de sus órdenes y las demás compras de la misma unidad.

| Señal | Efecto | Casos |
|---|---|---|
| La mitad o más de las órdenes menciona pacientes o fichas | debilita | 6 |
| Alguna orden menciona pacientes o fichas | debilita | 10 |
| El texto de alguna cotización nombra el tope de 100 UTM | refuerza | 72 |
| La unidad compró el mismo producto por licitación, convenio marco o compra coordinada en los 365 días anteriores | refuerza | 107 |
| Lo mismo, en los 365 días posteriores | refuerza | 91 |
| Las órdenes del caso suman más de 1.000 UTM | refuerza | 22 |
| La misma unidad y proveedor tienen tres casos o más (2020–2026) | contexto | 256 |

Con eso cada caso recibe una lectura:

- **Explicación visible**: la mitad o más de sus órdenes menciona pacientes o fichas. Comprar por paciente es una razón legítima para comprar en partes.
- **Con agravantes**: sin esa explicación, y además el texto nombra el tope, la unidad compra ese producto por otros procedimientos (así que la necesidad era conocida y licitable), o la suma pasa de 1.000 UTM.
- **Sin explicación visible**: ninguna de las dos cosas.

Ninguna lectura acredita ni descarta una infracción; ordena por dónde empezar la revisión documental. Que una orden no mencione pacientes no prueba que no lo fuera.

### Qué tan común es un solo oferente

Un solo oferente no es raro: de las 4.815 cotizaciones consultadas, 2.519 (52 %) recibieron ofertas de un solo proveedor. Por eso, para cada caso se calcula qué parte de las otras cotizaciones consultadas del mismo organismo tuvo un solo oferente, dejando fuera las del propio caso.

En 533 casos con todas sus cotizaciones hay al menos 20 cotizaciones del organismo para comparar. Si las cotizaciones de cada caso se parecieran a las demás de su organismo, se esperarían unos 72 casos con un solo oferente en todas; hay 129. La diferencia existe, pero es una referencia gruesa: las cotizaciones de un caso comparten producto y proveedor, así que no son independientes entre sí.

| Un solo oferente en las otras cotizaciones del organismo | Casos fuertes |
|---|---|
| Menos del 30 % | 3 |
| Entre 30 % y 50 % | 21 |
| 50 % o más | 68 |
| Sin cotizaciones suficientes para comparar | 14 |

Donde un solo oferente es lo habitual, que el caso lo tenga en todas sus cotizaciones agrega poco: pesan más el presupuesto fijado en el tope y las órdenes repetidas. Donde es poco frecuente, es una señal más informativa. La referencia sale de cotizaciones de otros casos marcados, no de todas las compras del organismo.

## 3. Dónde se concentran

| Organismo | Casos con solicitudes idénticas | Cotizaciones idénticas | Presupuestos (UTM) | Casos de un solo oferente en el tope |
|---|---|---|---|---|
| UNIVERSIDAD DE CHILE | 228 | 819 | 81.319 | 65 |
| HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | 49 | 147 | 14.530 | 18 |
| SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | 16 | 53 | 5.249 | 1 |
| Hospital Villarrica | 9 | 35 | 3.473 | 1 |
| HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR | 6 | 16 | 1.554 | 1 |
| HOSPITAL BASE OSORNO | 4 | 21 | 2.052 | 1 |
| SERVICIO DE SALUD ANTOFAGASTA HOSP C CIS | 3 | 6 | 596 | 1 |
| HOSPITAL PADRE ALBERTO HURTADO | 2 | 9 | 887 | 2 |
| SERVICIO DE SALUD DEL MAULE HOSPITAL DE CURICO | 2 | 4 | 393 | 1 |
| SERVICIO DE SALUD SUR HOSPITAL SANATORIO EL PINO | 2 | 9 | 877 | 1 |
| SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | 2 | 6 | 595 | 0 |
| SERVICIO NACIONAL DE SALUD HOSPITAL CARLOS VAN BUREN | 2 | 6 | 595 | 0 |
| HOSPITAL COMPLEJO ASISTENCIAL PADRE LAS CASAS | 1 | 4 | 398 | 1 |
| HOSPITAL DOCTOR HERNAN HENRIQUEZ ARAVENA | 1 | 4 | 400 | 1 |
| COMPLEJO ASISTENCIAL DR. SOTERO DEL RIO | 1 | 2 | 197 | 0 |
| CORP MUNICIP ANCUD PARA LA EDUCAC SALUD | 1 | 2 | 196 | 0 |
| I MUNICIPALIDAD DE COYHAIQUE | 1 | 2 | 200 | 0 |
| I MUNICIPALIDAD DE PUCHUNCAVI | 1 | 2 | 200 | 0 |
| ILUSTRE MUNICIPALIDAD DE PUTRE | 1 | 2 | 196 | 0 |
| SERVICIO DE SALUD ARAUCANIA NORTE HOSPITAL DE ANGOL | 1 | 2 | 186 | 0 |
| SERVICIO DE SALUD DEL LIBERTADOR B O'HIGGINS HOSPITAL REG RANCAGUA | 1 | 2 | 200 | 0 |
| SERVICIO DE SALUD DEL MAULE HOSPITAL DE LINARES | 1 | 2 | 195 | 0 |
| SERVICIO DE SALUD METROPOLITANA NORTE HOSPITAL SAN JOSE | 1 | 2 | 197 | 0 |
| SERVICIO DE SALUD VALDIVIA HOSPITAL BASE | 1 | 2 | 200 | 1 |
| SERVICIO NACIONAL DE PROTECCIÓN ESPECIALIZADA A LA NIÑEZ Y ADOLESCENCI | 1 | 2 | 199 | 0 |
| SERVICIO NACIONAL DE SALUD HOSPITAL DE PUERTO AYSEN | 1 | 2 | 195 | 0 |
| SERVICIO SALUD OCCIDENTE HOSPITAL DR FELIX BULNES CERDA | 1 | 2 | 198 | 0 |
| SUPERINTENDENCIA DE PENSIONES | 1 | 2 | 200 | 0 |
| SERVICIO NACIONAL ARAUCANIA SUR HOSPITAL DR ABRAHAM GODOY PENA LAUTARO | 0 | 0 | 0 | 2 |
| CORPORACION DE DESARROLLO SOCIAL DE BUIN | 0 | 0 | 0 | 1 |
| I MUNICIPALIDAD DE ANTOFAGASTA | 0 | 0 | 0 | 1 |
| I MUNICIPALIDAD DE CONCEPCION | 0 | 0 | 0 | 1 |
| I MUNICIPALIDAD DE PADRE HURTADO | 0 | 0 | 0 | 1 |
| I MUNICIPALIDAD DE QUILLOTA | 0 | 0 | 0 | 1 |
| ILUSTRE MUNICIPALIDAD DE MOLINA | 0 | 0 | 0 | 1 |
| SERV NAC SALUD HOSPITAL DE LOS ANDES | 0 | 0 | 0 | 1 |
| SERVICIO NACIONAL DE SALUD HOSPITAL DE LEBU | 0 | 0 | 0 | 1 |
| Servicio Local de Educación Pública Aysén | 0 | 0 | 0 | 1 |

## 4. Casos en detalle

12 casos, primero los con agravantes y dentro de cada lectura los de más solicitudes idénticas el mismo día, con un máximo de 2 por organismo. Los enlaces llevan a la orden en Mercado Público.

### 4.1 UNIVERSIDAD DE CHILE → TAKEDA CHILE SPA

- **Caso**: `FRAG-C9B9695DCCF1`, score 1,00.
- **Lectura**: con agravantes (suma sobre 1.000 UTM).
- **Unidad de compra**: Hospital Clínico Univ. de Chile - Unidad de Medicamentos (código 6122), Región Metropolitana de Santiago.
- **Proveedor**: TAKEDA CHILE SPA, RUT 76.572.453-8.
- **Producto principal**: Enzimas.
- **Órdenes**: 12, enviadas: 17-04-2025.
- **Suma**: $78.295.412 (1.146,2 UTM), 11,5 veces el tope.

Qué muestran los datos:

- 12 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 07-04-2025, entre las 12:42 y las 13:04. Presupuesto de cada una: 99,99 UTM en todas. Cada una pidió: 2 VI Enzimas.
- 12 de 12 órdenes se enviaron el mismo día que otra del caso.
- 12 de 12 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 12 de 12 órdenes tienen el mismo monto que otra del caso.
- Las 12 cotizaciones recibieron ofertas de un solo proveedor.
- Presupuesto publicado en las cotizaciones: 99,99 UTM en todas.
- Estuvieron abiertas entre 48,1 y 51,2 horas.
- La misma unidad y el mismo proveedor suman 4 casos con score alto (ambas versiones de la regla).
- En las otras 1.909 cotizaciones consultadas del mismo organismo, el 60 % tuvo un solo oferente.

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [5209-970-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-970-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1000-COT25 | 07-04-2025 12:42 | A | 99,99 | 1 |
| [5209-971-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-971-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1001-COT25 | 07-04-2025 12:45 | A | 99,99 | 1 |
| [5209-972-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-972-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1002-COT25 | 07-04-2025 12:46 | A | 99,99 | 1 |
| [5209-973-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-973-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1003-COT25 | 07-04-2025 12:53 | A | 99,99 | 1 |
| [5209-974-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-974-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1004-COT25 | 07-04-2025 12:55 | A | 99,99 | 1 |
| [5209-975-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-975-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1005-COT25 | 07-04-2025 12:56 | A | 99,99 | 1 |
| [5209-976-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-976-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1006-COT25 | 07-04-2025 12:57 | A | 99,99 | 1 |
| [5209-977-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-977-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1007-COT25 | 07-04-2025 12:59 | A | 99,99 | 1 |
| [5209-978-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-978-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1008-COT25 | 07-04-2025 13:00 | A | 99,99 | 1 |
| [5209-979-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-979-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1009-COT25 | 07-04-2025 13:02 | A | 99,99 | 1 |
| [5209-980-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-980-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1010-COT25 | 07-04-2025 13:03 | A | 99,99 | 1 |
| [5209-981-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=5209-981-AG25) | 17-04-2025 | $6.524.618 | 95,52 | 5209-1011-COT25 | 07-04-2025 13:04 | A | 99,99 | 1 |

### 4.2 UNIVERSIDAD DE CHILE → ALCON LABORATORIOS CHILE LTDA

- **Caso**: `FRAG-909B63DB7429`, score 0,79.
- **Lectura**: con agravantes (texto que nombra el tope, mismo producto por licitación o convenio, suma sobre 1.000 UTM).
- **Unidad de compra**: Hospital Clínico Univ. de Chile - Insumos Clínicos (código 1796), Región Metropolitana de Santiago.
- **Proveedor**: ALCON LABORATORIOS CHILE LTDA, RUT 86.537.600-6.
- **Producto principal**: Kits de vitrectomía oftalmológica.
- **Órdenes**: 14, enviadas: 20-08-2026 al 21-08-2026.
- **Suma**: $80.693.829 (1.126,2 UTM), 11,3 veces el tope.

Qué muestran los datos:

- 11 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 17-08-2026, entre las 15:56 y las 17:14. Presupuesto de cada una: 100,00 UTM en todas. Cada una pidió: 10 EA Kits de vitrectomía oftalmológica.
- 3 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 17-08-2026, entre las 16:41 y las 16:46. Presupuesto de cada una: 100,00 UTM en todas. Cada una pidió: 60 EA Kits de vitrectomía oftalmológica.
- 14 de 14 órdenes se enviaron el mismo día que otra del caso.
- 3 de 14 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 13 de 14 órdenes tienen el mismo monto que otra del caso.
- En 1 de las 14 cotizaciones cotizó más de un proveedor (hasta 2); en todas se eligió al mismo.
- Presupuesto publicado en las cotizaciones: 100,00 UTM en todas.
- Estuvieron abiertas entre 48,0 y 49,0 horas.
- El texto de 14 cotizaciones nombra el tope de 100 UTM: «Requisitos para ser seleccionado en compra ágil menor a 100 UTM».
- La misma unidad compró el mismo producto por licitación, convenio marco o compra coordinada en los 365 días anteriores (1 órdenes) o posteriores (0 órdenes) al caso.
- La misma unidad y el mismo proveedor suman 46 casos con score alto (ambas versiones de la regla).

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [800-5015-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5015-AG26) | 20-08-2026 | $5.982.820 | 83,50 | 800-5865-COT26 | 17-08-2026 15:56 | A | 100,00 | 1 |
| [800-5018-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5018-AG26) | 20-08-2026 | $5.982.820 | 83,50 | 800-5868-COT26 | 17-08-2026 15:58 | A | 100,00 | 1 |
| [800-5019-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5019-AG26) | 20-08-2026 | $5.982.820 | 83,50 | 800-5869-COT26 | 17-08-2026 16:00 | A | 100,00 | 1 |
| [800-5020-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5020-AG26) | 20-08-2026 | $5.982.820 | 83,50 | 800-5870-COT26 | 17-08-2026 16:02 | A | 100,00 | 1 |
| [800-5021-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5021-AG26) | 20-08-2026 | $5.631.175 | 78,59 | 800-5873-COT26 | 17-08-2026 16:06 | A | 100,00 | 1 |
| [800-5022-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5022-AG26) | 20-08-2026 | $5.631.175 | 78,59 | 800-5875-COT26 | 17-08-2026 16:08 | A | 100,00 | 1 |
| [800-5023-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5023-AG26) | 20-08-2026 | $5.631.175 | 78,59 | 800-5876-COT26 | 17-08-2026 16:10 | A | 100,00 | 1 |
| [800-5024-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5024-AG26) | 20-08-2026 | $5.631.175 | 78,59 | 800-5878-COT26 | 17-08-2026 16:12 | A | 100,00 | 1 |
| [800-5041-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5041-AG26) | 21-08-2026 | $6.624.278 | 92,45 | 800-5882-COT26 | 17-08-2026 16:41 | B | 100,00 | 1 |
| [800-5042-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5042-AG26) | 21-08-2026 | $6.624.278 | 92,45 | 800-5883-COT26 | 17-08-2026 16:43 | B | 100,00 | 1 |
| [800-5045-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5045-AG26) | 21-08-2026 | $6.624.278 | 92,45 | 800-5884-COT26 | 17-08-2026 16:46 | B | 100,00 | 1 |
| [800-5047-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5047-AG26) | 21-08-2026 | $1.879.486 | 26,23 | 800-5885-COT26 | 17-08-2026 17:04 | A | 100,00 | 2 |
| [800-5048-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5048-AG26) | 21-08-2026 | $6.242.764 | 87,13 | 800-5886-COT26 | 17-08-2026 17:08 | A | 100,00 | 1 |
| [800-5050-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=800-5050-AG26) | 21-08-2026 | $6.242.764 | 87,13 | 800-5887-COT26 | 17-08-2026 17:14 | A | 100,00 | 1 |

### 4.3 Hospital Villarrica → EQUIPOS MÉDICOS CHILE SPA

- **Caso**: `FRAG-CD1A72CF03E6`, score 0,97.
- **Lectura**: con agravantes (mismo producto por licitación o convenio).
- **Unidad de compra**: Hospital Villarrica (código 2947), Región de la Araucanía.
- **Proveedor**: EQUIPOS MÉDICOS CHILE SPA, RUT 77.354.084-5.
- **Producto principal**: Sondas quirúrgicas.
- **Órdenes**: 7, enviadas: 21-11-2025.
- **Suma**: $44.957.010 (646,5 UTM), 6,5 veces el tope.

Qué muestran los datos:

- 7 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 03-11-2025, entre las 07:51 y las 08:17. Presupuesto de cada una: 99,22 UTM en todas. Cada una pidió: 300 EA Sondas quirúrgicas.
- 7 de 7 órdenes se enviaron el mismo día que otra del caso.
- 7 de 7 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 7 de 7 órdenes tienen el mismo monto que otra del caso.
- En 7 de las 7 cotizaciones cotizó más de un proveedor (hasta 3); en todas se eligió al mismo.
- Presupuesto publicado en las cotizaciones: 99,22 UTM en todas.
- Estuvieron abiertas entre 24,2 y 24,6 horas.
- La misma unidad compró el mismo producto por licitación, convenio marco o compra coordinada en los 365 días anteriores (20 órdenes) o posteriores (12 órdenes) al caso.

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [1952-7419-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1952-7419-AG25) | 21-11-2025 | $6.422.430 | 92,35 | 1952-1326-COT25 | 03-11-2025 08:11 | A | 99,22 | 3 |
| [1952-7420-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1952-7420-AG25) | 21-11-2025 | $6.422.430 | 92,35 | 1952-1327-COT25 | 03-11-2025 08:13 | A | 99,22 | 2 |
| [1952-7422-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1952-7422-AG25) | 21-11-2025 | $6.422.430 | 92,35 | 1952-1328-COT25 | 03-11-2025 08:17 | A | 99,22 | 3 |
| [1952-7424-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1952-7424-AG25) | 21-11-2025 | $6.422.430 | 92,35 | 1952-1322-COT25 | 03-11-2025 07:51 | A | 99,22 | 3 |
| [1952-7425-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1952-7425-AG25) | 21-11-2025 | $6.422.430 | 92,35 | 1952-1325-COT25 | 03-11-2025 08:08 | A | 99,22 | 3 |
| [1952-7426-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1952-7426-AG25) | 21-11-2025 | $6.422.430 | 92,35 | 1952-1324-COT25 | 03-11-2025 08:02 | A | 99,22 | 2 |
| [1952-7427-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1952-7427-AG25) | 21-11-2025 | $6.422.430 | 92,35 | 1952-1323-COT25 | 03-11-2025 07:58 | A | 99,22 | 3 |

### 4.4 HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ → CSL Behring SpA

- **Caso**: `FRAG-CD16A779DD79`, score 0,97.
- **Lectura**: con agravantes (texto que nombra el tope).
- **Unidad de compra**: medicamentos, oxigeno y trauma (código 812030), Región Metropolitana de Santiago.
- **Proveedor**: CSL Behring SpA, RUT 76.432.529-K.
- **Producto principal**: Albúmina humana.
- **Órdenes**: 7, enviadas: 12-08-2025.
- **Suma**: $47.322.730 (689,4 UTM), 6,9 veces el tope.

Qué muestran los datos:

- 7 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 04-08-2025, entre las 16:27 y las 16:39. Presupuesto de cada una: 99,06 UTM en todas. Cada una pidió: 190 EA Albúmina humana.
- 7 de 7 órdenes se enviaron el mismo día que otra del caso.
- 7 de 7 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 7 de 7 órdenes tienen el mismo monto que otra del caso.
- En 7 de las 7 cotizaciones cotizó más de un proveedor (hasta 2); en todas se eligió al mismo.
- Presupuesto publicado en las cotizaciones: 99,06 UTM en todas.
- Estuvieron abiertas entre 65,6 y 66,2 horas.
- El texto de 7 cotizaciones nombra el tope de 100 UTM: «Favor si el monto supera las 100 UTM cotizar a 1$ adjuntando cotización».
- La misma unidad y el mismo proveedor suman 2 casos con score alto (ambas versiones de la regla).

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [812030-1196-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1196-AG25) | 12-08-2025 | $6.760.390 | 98,48 | 812030-1308-COT25 | 04-08-2025 16:39 | A | 99,06 | 2 |
| [812030-1197-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1197-AG25) | 12-08-2025 | $6.760.390 | 98,48 | 812030-1306-COT25 | 04-08-2025 16:37 | A | 99,06 | 2 |
| [812030-1201-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1201-AG25) | 12-08-2025 | $6.760.390 | 98,48 | 812030-1300-COT25 | 04-08-2025 16:32 | A | 99,06 | 2 |
| [812030-1202-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1202-AG25) | 12-08-2025 | $6.760.390 | 98,48 | 812030-1299-COT25 | 04-08-2025 16:31 | A | 99,06 | 2 |
| [812030-1203-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1203-AG25) | 12-08-2025 | $6.760.390 | 98,48 | 812030-1298-COT25 | 04-08-2025 16:30 | A | 99,06 | 2 |
| [812030-1204-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1204-AG25) | 12-08-2025 | $6.760.390 | 98,48 | 812030-1296-COT25 | 04-08-2025 16:28 | A | 99,06 | 2 |
| [812030-1205-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1205-AG25) | 12-08-2025 | $6.760.390 | 98,48 | 812030-1295-COT25 | 04-08-2025 16:27 | A | 99,06 | 2 |

### 4.5 HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ → INDUSTRIAL Y COMERCIAL BAXTER DE CHILE LTDA

- **Caso**: `FRAG-E5217D9E8D75`, score 0,97.
- **Lectura**: con agravantes (texto que nombra el tope).
- **Unidad de compra**: medicamentos, oxigeno y trauma (código 812030), Región Metropolitana de Santiago.
- **Proveedor**: INDUSTRIAL Y COMERCIAL BAXTER DE CHILE LTDA, RUT 78.366.970-6.
- **Producto principal**: Sevoflurano.
- **Órdenes**: 7, enviadas: 14-07-2025.
- **Suma**: $45.581.760 (661,3 UTM), 6,6 veces el tope.

Qué muestran los datos:

- 6 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 07-07-2025, entre las 16:02 y las 16:08. Presupuesto de cada una: 98,66 UTM en todas. Cada una pidió: 96 EA Sevoflurano.
- 7 de 7 órdenes se enviaron el mismo día que otra del caso.
- 7 de 7 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 7 de 7 órdenes tienen el mismo monto que otra del caso.
- En 7 de las 7 cotizaciones cotizó más de un proveedor (hasta 4); en todas se eligió al mismo.
- Presupuesto publicado en las cotizaciones: 98,66 UTM en todas.
- Estuvieron abiertas entre 48,2 y 48,6 horas.
- El texto de 7 cotizaciones nombra el tope de 100 UTM: «Favor si el monto supera las 100 UTM cotizar a 1$ adjuntando cotización».
- La misma unidad y el mismo proveedor suman 6 casos con score alto (ambas versiones de la regla).

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [812030-1084-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1084-AG25) | 14-07-2025 | $6.511.680 | 94,48 | 812030-1205-COT25 | 07-07-2025 16:08 | A | 98,66 | 4 |
| [812030-1085-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1085-AG25) | 14-07-2025 | $6.511.680 | 94,48 | 812030-1204-COT25 | 07-07-2025 16:07 | A | 98,66 | 3 |
| [812030-1086-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1086-AG25) | 14-07-2025 | $6.511.680 | 94,48 | 812030-1203-COT25 | 07-07-2025 16:06 | A | 98,66 | 3 |
| [812030-1087-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1087-AG25) | 14-07-2025 | $6.511.680 | 94,48 | 812030-1200-COT25 | 07-07-2025 16:03 | A | 98,66 | 3 |
| [812030-1088-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1088-AG25) | 14-07-2025 | $6.511.680 | 94,48 | 812030-1199-COT25 | 07-07-2025 16:02 | A | 98,66 | 4 |
| [812030-1089-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1089-AG25) | 14-07-2025 | $6.511.680 | 94,48 | 812030-1197-COT25 | 07-07-2025 15:59 |  | 98,66 | 4 |
| [812030-1095-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=812030-1095-AG25) | 14-07-2025 | $6.511.680 | 94,48 | 812030-1202-COT25 | 07-07-2025 16:05 | A | 98,66 | 3 |

### 4.6 SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS → LABORATORIO BIOTOSCANA FARMA SPA

- **Caso**: `FRAG-E0FB1886B7FD`, score 0,68.
- **Lectura**: con agravantes (mismo producto por licitación o convenio).
- **Unidad de compra**: SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE D (código 2637), Región Metropolitana de Santiago.
- **Proveedor**: LABORATORIO BIOTOSCANA FARMA SPA, RUT 79.873.270-6.
- **Producto principal**: Dosificadores de medicamentos y pastillas o accesorios.
- **Órdenes**: 9, enviadas: 19-01-2026 al 23-01-2026.
- **Suma**: $48.250.978 (691,8 UTM), 6,9 veces el tope.

Qué muestran los datos:

- 5 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 15-01-2026, entre las 10:45 y las 10:58. Presupuesto de cada una: 100,00 UTM en todas. Cada una pidió: 180 CMP Dosificadores de medicamentos y pastillas o accesorios.
- 2 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 19-01-2026, entre las 15:13 y las 15:15. Presupuesto de cada una: 100,00 UTM en todas. Cada una pidió: 180 CMP Dosificadores de medicamentos y pastillas o accesorios.
- 6 de 9 órdenes se enviaron el mismo día que otra del caso.
- 2 de 9 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 7 de 9 órdenes tienen el mismo monto que otra del caso.
- En 3 de las 9 cotizaciones cotizó más de un proveedor (hasta 2); en todas se eligió al mismo.
- Presupuesto publicado en las cotizaciones: entre 33,40 y 100,00 UTM.
- Estuvieron abiertas entre 48,4 y 96,9 horas.
- La misma unidad compró el mismo producto por licitación, convenio marco o compra coordinada en los 365 días anteriores (327 órdenes) o posteriores (388 órdenes) al caso.

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [1641-8556-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-8556-AG26) | 19-01-2026 | $5.999.742 | 86,02 | 1641-321-COT26 | 15-01-2026 10:45 | A | 100,00 | 1 |
| [1641-8611-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-8611-AG26) | 20-01-2026 | $5.999.742 | 86,02 | 1641-322-COT26 | 15-01-2026 10:50 | A | 100,00 | 1 |
| [1641-8697-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-8697-AG26) | 21-01-2026 | $5.999.742 | 86,02 | 1641-324-COT26 | 15-01-2026 10:52 | A | 100,00 | 1 |
| [1641-8698-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-8698-AG26) | 21-01-2026 | $5.999.742 | 86,02 | 1641-325-COT26 | 15-01-2026 10:55 | A | 100,00 | 1 |
| [1641-8700-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-8700-AG26) | 22-01-2026 | $2.999.871 | 43,01 | 1641-327-COT26 | 15-01-2026 11:04 |  | 46,09 | 1 |
| [1641-8699-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-8699-AG26) | 23-01-2026 | $5.999.742 | 86,02 | 1641-326-COT26 | 15-01-2026 10:58 | A | 100,00 | 1 |
| [1641-8788-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-8788-AG26) | 23-01-2026 | $6.536.741 | 93,72 | 1641-396-COT26 | 19-01-2026 15:13 | B | 100,00 | 2 |
| [1641-8790-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-8790-AG26) | 23-01-2026 | $6.536.741 | 93,72 | 1641-397-COT26 | 19-01-2026 15:15 | B | 100,00 | 2 |
| [1641-8792-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-8792-AG26) | 23-01-2026 | $2.178.914 | 31,24 | 1641-398-COT26 | 19-01-2026 15:18 |  | 33,40 | 2 |

### 4.7 SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS → INFAR SPA

- **Caso**: `FRAG-EDA99266ED71`, score 0,79.
- **Lectura**: con agravantes (mismo producto por licitación o convenio).
- **Unidad de compra**: SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE D (código 2637), Región Metropolitana de Santiago.
- **Proveedor**: INFAR SPA, RUT 76.262.422-2.
- **Producto principal**: Dosificadores de medicamentos y pastillas o accesorios.
- **Órdenes**: 8, enviadas: 12-03-2025 al 21-03-2025.
- **Suma**: $54.264.000 (797,6 UTM), 8,0 veces el tope.

Qué muestran los datos:

- 5 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 11-03-2025, entre las 09:52 y las 09:58. Presupuesto de cada una: entre 98,48 y 99,95 UTM. Cada una pidió: 448 CMP Dosificadores de medicamentos y pastillas o accesorios.
- 2 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 14-03-2025, entre las 13:58 y las 13:59. Presupuesto de cada una: 98,48 UTM en todas. Cada una pidió: 600 CMP Dosificadores de medicamentos y pastillas o accesorios.
- 2 de 8 órdenes se enviaron el mismo día que otra del caso.
- 8 de 8 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 8 de 8 órdenes tienen el mismo monto que otra del caso.
- Las 8 cotizaciones recibieron ofertas de un solo proveedor.
- Presupuesto publicado en las cotizaciones: entre 98,48 y 99,95 UTM.
- Estuvieron abiertas entre 24,0 y 87,9 horas.
- La misma unidad compró el mismo producto por licitación, convenio marco o compra coordinada en los 365 días anteriores (125 órdenes) o posteriores (356 órdenes) al caso.
- En las otras 115 cotizaciones consultadas del mismo organismo, el 30 % tuvo un solo oferente.

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [1641-13698-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-13698-AG25) | 12-03-2025 | $6.783.000 | 99,70 | 1641-1814-COT25 | 11-03-2025 09:52 | A | 98,48 | 1 |
| [1641-13723-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-13723-AG25) | 13-03-2025 | $6.783.000 | 99,70 | 1641-1815-COT25 | 11-03-2025 09:54 | A | 98,48 | 1 |
| [1641-13778-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-13778-AG25) | 14-03-2025 | $6.783.000 | 99,70 | 1641-1816-COT25 | 11-03-2025 09:55 | A | 99,95 | 1 |
| [1641-13815-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-13815-AG25) | 17-03-2025 | $6.783.000 | 99,70 | 1641-1817-COT25 | 11-03-2025 09:56 | A | 98,48 | 1 |
| [1641-13866-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-13866-AG25) | 18-03-2025 | $6.783.000 | 99,70 | 1641-1818-COT25 | 11-03-2025 09:58 | A | 98,48 | 1 |
| [1641-17159-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-17159-AG25) | 19-03-2025 | $6.783.000 | 99,70 | 1641-1874-COT25 | 13-03-2025 16:04 |  | 98,48 | 1 |
| [1641-17256-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-17256-AG25) | 21-03-2025 | $6.783.000 | 99,70 | 1641-1882-COT25 | 14-03-2025 13:58 | B | 98,48 | 1 |
| [1641-21731-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1641-21731-AG25) | 21-03-2025 | $6.783.000 | 99,70 | 1641-1884-COT25 | 14-03-2025 13:59 | B | 98,48 | 1 |

### 4.8 HOSPITAL PADRE ALBERTO HURTADO → JOHNSON Y JOHNSON DE CHILE S A

- **Caso**: `FRAG-9B4288737C80`, score 0,70.
- **Lectura**: con agravantes (mismo producto por licitación o convenio).
- **Unidad de compra**: Bienes y Servicios (código 1057503), Región Metropolitana de Santiago.
- **Proveedor**: JOHNSON Y JOHNSON DE CHILE S A, RUT 93.745.000-1.
- **Producto principal**: Dispositivos de sujeción protésica o accesorios.
- **Órdenes**: 10, enviadas: 08-08-2025.
- **Suma**: $54.888.750 (799,6 UTM), 8,0 veces el tope.

Qué muestran los datos:

- 3 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 25-07-2025, entre las 14:37 y las 15:16. Presupuesto de cada una: 98,66 UTM en todas. Cada una pidió: 2 KIT Dispositivos de sujeción protésica o accesorios.
- 4 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 25-07-2025, entre las 14:39 y las 15:13. Presupuesto de cada una: 98,66 UTM en todas. Cada una pidió: 3 KIT Dispositivos de sujeción protésica o accesorios.
- 10 de 10 órdenes se enviaron el mismo día que otra del caso.
- 3 de 10 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 2 de 10 órdenes tienen el mismo monto que otra del caso.
- Las 10 cotizaciones recibieron ofertas de un solo proveedor.
- Presupuesto publicado en las cotizaciones: 98,66 UTM en todas.
- Estuvieron abiertas entre 138,7 y 140,8 horas.
- La misma unidad compró el mismo producto por licitación, convenio marco o compra coordinada en los 365 días anteriores (42 órdenes) o posteriores (174 órdenes) al caso.
- La misma unidad y el mismo proveedor suman 6 casos con score alto (ambas versiones de la regla).
- En las otras 21 cotizaciones consultadas del mismo organismo, el 81 % tuvo un solo oferente.

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [1057503-11394-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057503-11394-AG25) | 08-08-2025 | $6.021.400 | 87,72 | 1057503-2342-COT25 | 25-07-2025 14:37 | A | 98,66 | 1 |
| [1057503-11395-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057503-11395-AG25) | 08-08-2025 | $6.783.000 | 98,81 | 1057503-2343-COT25 | 25-07-2025 14:39 | B | 98,66 | 1 |
| [1057503-11396-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057503-11396-AG25) | 08-08-2025 | $6.783.000 | 98,81 | 1057503-2344-COT25 | 25-07-2025 14:44 | B | 98,66 | 1 |
| [1057503-11397-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057503-11397-AG25) | 08-08-2025 | $6.747.300 | 98,29 | 1057503-2345-COT25 | 25-07-2025 15:04 |  | 98,66 | 1 |
| [1057503-11398-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057503-11398-AG25) | 08-08-2025 | $5.301.450 | 77,23 | 1057503-2346-COT25 | 25-07-2025 15:06 | B | 98,66 | 1 |
| [1057503-11399-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057503-11399-AG25) | 08-08-2025 | $5.497.800 | 80,09 | 1057503-2347-COT25 | 25-07-2025 15:08 |  | 98,66 | 1 |
| [1057503-11400-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057503-11400-AG25) | 08-08-2025 | $3.927.000 | 57,21 | 1057503-2349-COT25 | 25-07-2025 15:10 |  | 98,66 | 1 |
| [1057503-11401-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057503-11401-AG25) | 08-08-2025 | $5.355.000 | 78,01 | 1057503-2351-COT25 | 25-07-2025 15:13 | B | 98,66 | 1 |
| [1057503-11402-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057503-11402-AG25) | 08-08-2025 | $4.188.800 | 61,02 | 1057503-2352-COT25 | 25-07-2025 15:15 | A | 98,66 | 1 |
| [1057503-11403-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057503-11403-AG25) | 08-08-2025 | $4.284.000 | 62,41 | 1057503-2353-COT25 | 25-07-2025 15:16 | A | 98,66 | 1 |

### 4.9 HOSPITAL COMPLEJO ASISTENCIAL PADRE LAS CASAS → BIOMERIEUX CHILE SPA

- **Caso**: `FRAG-13E64685E44F`, score 0,78.
- **Lectura**: con agravantes (mismo producto por licitación o convenio).
- **Unidad de compra**: HOSPITAL COMPLEJO ASISTENCIAL PADRE LAS CASAS (código 1171142), Región de la Araucanía.
- **Proveedor**: BIOMERIEUX CHILE SPA, RUT 96.659.920-0.
- **Producto principal**: Unidades de laboratorio.
- **Órdenes**: 10, enviadas: 30-05-2025 al 13-06-2025.
- **Suma**: $46.174.487 (672,2 UTM), 6,7 veces el tope.

Qué muestran los datos:

- 4 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 20-05-2025, entre las 12:29 y las 12:41. Presupuesto de cada una: 99,49 UTM en todas. Cada una pidió: 20 BX Unidades de laboratorio.
- 8 de 10 órdenes se enviaron el mismo día que otra del caso.
- 5 de 10 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 7 de 10 órdenes tienen el mismo monto que otra del caso.
- En 2 de las 10 cotizaciones cotizó más de un proveedor (hasta 2); en todas se eligió al mismo.
- Presupuesto publicado en las cotizaciones: entre 58,27 y 100,00 UTM.
- Estuvieron abiertas entre 72,3 y 89,8 horas.
- La misma unidad compró el mismo producto por licitación, convenio marco o compra coordinada en los 365 días anteriores (0 órdenes) o posteriores (3 órdenes) al caso.
- La misma unidad y el mismo proveedor suman 5 casos con score alto (ambas versiones de la regla).

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [1171142-2605-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1171142-2605-AG25) | 30-05-2025 | $1.759.367 | 25,63 | 1171142-1260-COT25 | 20-05-2025 12:58 |  | 72,84 | 1 |
| [1171142-2608-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1171142-2608-AG25) | 30-05-2025 | $6.861.533 | 99,95 | 1171142-1253-COT25 | 20-05-2025 12:23 |  | 100,00 | 1 |
| [1171142-2609-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1171142-2609-AG25) | 30-05-2025 | $6.861.533 | 99,95 | 1171142-1254-COT25 | 20-05-2025 12:29 | A | 99,49 | 1 |
| [1171142-2610-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1171142-2610-AG25) | 30-05-2025 | $6.861.533 | 99,95 | 1171142-1255-COT25 | 20-05-2025 12:32 | A | 99,49 | 1 |
| [1171142-2619-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1171142-2619-AG25) | 30-05-2025 | $6.861.533 | 99,95 | 1171142-1256-COT25 | 20-05-2025 12:36 | A | 99,49 | 1 |
| [1171142-2643-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1171142-2643-AG25) | 30-05-2025 | $879.684 | 12,81 | 1171142-1258-COT25 | 20-05-2025 12:50 |  | 58,27 | 1 |
| [1171142-2620-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1171142-2620-AG25) | 03-06-2025 | $6.861.533 | 99,75 | 1171142-1257-COT25 | 20-05-2025 12:41 | A | 99,49 | 1 |
| [1171142-2642-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1171142-2642-AG25) | 03-06-2025 | $879.684 | 12,79 | 1171142-1259-COT25 | 20-05-2025 12:54 |  | 72,84 | 1 |
| [1171142-2820-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1171142-2820-AG25) | 09-06-2025 | $5.934.768 | 86,28 | 1171142-1203-COT25 | 17-05-2025 13:06 |  | 99,06 | 2 |
| [1171142-2882-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1171142-2882-AG25) | 13-06-2025 | $2.413.320 | 35,08 | 1171142-1251-COT25 | 20-05-2025 11:59 |  | 100,00 | 2 |

### 4.10 HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR → COMERCIAL MEDTRONIC CHILE LTDA

- **Caso**: `FRAG-D5EF121F5BAB`, score 0,79.
- **Lectura**: con agravantes (mismo producto por licitación o convenio).
- **Unidad de compra**: Hospital Dr. Gustavo Fricke (código 1604), Región de Valparaíso.
- **Proveedor**: COMERCIAL MEDTRONIC CHILE LTDA, RUT 77.237.150-0.
- **Producto principal**: Dispositivos endoscópicos de sutura.
- **Órdenes**: 11, enviadas: 01-04-2026 al 17-04-2026.
- **Suma**: $62.784.876 (898,4 UTM), 9,0 veces el tope.

Qué muestran los datos:

- 2 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 26-03-2026, entre las 08:38 y las 08:49. Presupuesto de cada una: entre 95,87 y 97,30 UTM. Cada una pidió: 14 EA Dispositivos endoscópicos de sutura.
- 3 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 06-04-2026, entre las 15:54 y las 16:04. Presupuesto de cada una: entre 94,44 y 97,30 UTM. Cada una pidió: 14 EA Dispositivos endoscópicos de sutura.
- 7 de 11 órdenes se enviaron el mismo día que otra del caso.
- 8 de 11 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 7 de 11 órdenes tienen el mismo monto que otra del caso.
- En 11 de las 11 cotizaciones cotizó más de un proveedor (hasta 4); en todas se eligió al mismo.
- Presupuesto publicado en las cotizaciones: entre 42,93 y 97,30 UTM.
- Estuvieron abiertas entre 48,2 y 146,1 horas.
- La misma unidad compró el mismo producto por licitación, convenio marco o compra coordinada en los 365 días anteriores (3 órdenes) o posteriores (13 órdenes) al caso.
- La misma unidad y el mismo proveedor suman 25 casos con score alto (ambas versiones de la regla).

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [608-3988-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-3988-AG26) | 01-04-2026 | $6.763.960 | 96,78 | 608-1884-COT26 | 26-03-2026 08:38 | A | 95,87 | 3 |
| [608-4061-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-4061-AG26) | 02-04-2026 | $6.763.960 | 96,78 | 608-1887-COT26 | 26-03-2026 08:49 | A | 97,30 | 3 |
| [608-4297-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-4297-AG26) | 07-04-2026 | $6.763.960 | 96,78 | 608-2006-COT26 | 31-03-2026 16:47 |  | 95,87 | 3 |
| [608-4537-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-4537-AG26) | 10-04-2026 | $3.132.318 | 44,82 | 608-2203-COT26 | 06-04-2026 15:24 |  | 45,79 | 2 |
| [608-4539-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-4539-AG26) | 10-04-2026 | $6.763.960 | 96,78 | 608-2205-COT26 | 06-04-2026 15:54 | B | 97,30 | 4 |
| [608-4540-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-4540-AG26) | 10-04-2026 | $2.882.418 | 41,24 | 608-2207-COT26 | 06-04-2026 16:01 |  | 45,79 | 2 |
| [608-4542-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-4542-AG26) | 10-04-2026 | $6.595.694 | 94,37 | 608-2208-COT26 | 06-04-2026 16:02 | B | 94,44 | 2 |
| [608-4544-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-4544-AG26) | 10-04-2026 | $6.763.960 | 96,78 | 608-2209-COT26 | 06-04-2026 16:04 | B | 97,30 | 3 |
| [608-4775-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-4775-AG26) | 16-04-2026 | $2.826.726 | 40,45 | 608-2378-COT26 | 11-04-2026 11:29 |  | 42,93 | 2 |
| [608-4777-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-4777-AG26) | 16-04-2026 | $6.763.960 | 96,78 | 608-2379-COT26 | 11-04-2026 11:31 |  | 94,44 | 3 |
| [608-4808-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-4808-AG26) | 17-04-2026 | $6.763.960 | 96,78 | 608-2434-COT26 | 13-04-2026 16:55 |  | 97,30 | 2 |

### 4.11 HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR → COMERCIAL MEDTRONIC CHILE LTDA

- **Caso**: `FRAG-EA48F0013B6A`, score 0,70.
- **Lectura**: con agravantes (mismo producto por licitación o convenio).
- **Unidad de compra**: Hospital Dr. Gustavo Fricke (código 1604), Región de Valparaíso.
- **Proveedor**: COMERCIAL MEDTRONIC CHILE LTDA, RUT 77.237.150-0.
- **Producto principal**: Dispositivos endoscópicos de sutura.
- **Órdenes**: 4, enviadas: 14-08-2026.
- **Suma**: $25.130.420 (350,7 UTM), 3,5 veces el tope.

Qué muestran los datos:

- 3 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 08-08-2026, entre las 17:13 y las 17:20. Presupuesto de cada una: 97,70 UTM en todas. Cada una pidió: 14 EA Dispositivos endoscópicos de sutura.
- 4 de 4 órdenes se enviaron el mismo día que otra del caso.
- 3 de 4 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 2 de 4 órdenes tienen el mismo monto que otra del caso.
- Las 4 cotizaciones recibieron ofertas de un solo proveedor.
- Presupuesto publicado en las cotizaciones: entre 68,93 y 97,70 UTM.
- Estuvieron abiertas entre 112,2 y 112,6 horas.
- La misma unidad compró el mismo producto por licitación, convenio marco o compra coordinada en los 365 días anteriores (11 órdenes) o posteriores (6 órdenes) al caso.
- La misma unidad y el mismo proveedor suman 25 casos con score alto (ambas versiones de la regla).
- En las otras 45 cotizaciones consultadas del mismo organismo, el 24 % tuvo un solo oferente.

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [608-9789-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-9789-AG26) | 14-08-2026 | $6.763.960 | 94,40 | 608-4969-COT26 | 08-08-2026 17:13 | A | 97,70 | 1 |
| [608-9790-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-9790-AG26) | 14-08-2026 | $4.938.500 | 68,93 | 608-4970-COT26 | 08-08-2026 17:16 |  | 68,93 | 1 |
| [608-9791-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-9791-AG26) | 14-08-2026 | $6.664.000 | 93,01 | 608-4971-COT26 | 08-08-2026 17:18 | A | 97,70 | 1 |
| [608-9792-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=608-9792-AG26) | 14-08-2026 | $6.763.960 | 94,40 | 608-4972-COT26 | 08-08-2026 17:20 | A | 97,70 | 1 |

### 4.12 SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA → ALCON LABORATORIOS CHILE LTDA

- **Caso**: `FRAG-02D21C93A5D3`, score 0,67.
- **Lectura**: con agravantes (suma sobre 1.000 UTM).
- **Unidad de compra**: Bienes y Servicios (código 1057439), Región de Coquimbo.
- **Proveedor**: ALCON LABORATORIOS CHILE LTDA, RUT 86.537.600-6.
- **Producto principal**: Sets de instrumentos médicos oftalmológicos.
- **Órdenes**: 42, enviadas: 05-01-2026 al 27-03-2026.
- **Suma**: $216.068.816 (3.098,7 UTM), 31,0 veces el tope.

Qué muestran los datos:

- 2 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 09-02-2026, entre las 10:26 y las 10:29. Presupuesto de cada una: 99,12 UTM en todas. Cada una pidió: 10 EA Sets de instrumentos médicos oftalmológicos.
- 2 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y unidades) y se publicaron el 11-02-2026, entre las 10:57 y las 10:59. Presupuesto de cada una: 99,12 UTM en todas. Cada una pidió: 10 EA Sets de instrumentos médicos oftalmológicos.
- 22 de 42 órdenes se enviaron el mismo día que otra del caso.
- 19 de 42 órdenes están entre el 90 % y el 100 % del tope de 100 UTM.
- 22 de 42 órdenes tienen el mismo monto que otra del caso.
- En 11 de las 42 cotizaciones cotizó más de un proveedor (hasta 5); en todas se eligió al mismo.
- Presupuesto publicado en las cotizaciones: entre 17,24 y 99,98 UTM.
- Estuvieron abiertas entre 48,0 y 365,4 horas.
- La misma unidad y el mismo proveedor suman 9 casos con score alto (ambas versiones de la regla).

La columna Solicitud marca con la misma letra las cotizaciones que pidieron exactamente lo mismo el mismo día.

| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud | Presupuesto (UTM) | Ofertas |
|---|---|---|---|---|---|---|---|---|
| [1057439-31-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-31-AG26) | 05-01-2026 | $5.394.080 | 77,33 | 1057439-4659-COT25 | 29-12-2025 16:51 |  | 76,21 | 3 |
| [1057439-79-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-79-AG26) | 08-01-2026 | $3.213.119 | 46,07 | 1057439-4662-COT25 | 29-12-2025 17:17 |  | 50,33 | 3 |
| [1057439-80-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-80-AG26) | 08-01-2026 | $1.354.220 | 19,42 | 1057439-7-COT26 | 05-01-2026 08:41 |  | 28,67 | 3 |
| [1057439-73-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-73-AG26) | 09-01-2026 | $6.834.265 | 97,98 | 1057439-8-COT26 | 05-01-2026 08:44 |  | 99,64 | 1 |
| [1057439-158-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-158-AG26) | 12-01-2026 | $6.834.265 | 97,98 | 1057439-43-COT26 | 07-01-2026 09:19 |  | 99,93 | 1 |
| [1057439-20046-AG25](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-20046-AG25) | 15-01-2026 | $6.040.440 | 86,60 | 1057439-4093-COT25 | 12-11-2025 16:48 |  | 99,94 | 1 |
| [1057439-245-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-245-AG26) | 15-01-2026 | $6.606.456 | 94,71 | 1057439-97-COT26 | 13-01-2026 08:58 |  | 99,93 | 1 |
| [1057439-306-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-306-AG26) | 19-01-2026 | $1.190.309 | 17,07 | 1057439-261-COT26 | 15-01-2026 11:23 |  | 21,51 | 2 |
| [1057439-314-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-314-AG26) | 19-01-2026 | $6.149.016 | 88,16 | 1057439-165-COT26 | 13-01-2026 16:52 |  | 99,93 | 2 |
| [1057439-373-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-373-AG26) | 20-01-2026 | $6.834.265 | 97,98 | 1057439-316-COT26 | 16-01-2026 10:49 |  | 99,93 | 1 |
| [1057439-545-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-545-AG26) | 26-01-2026 | $6.793.432 | 97,40 | 1057439-457-COT26 | 21-01-2026 14:57 |  | 99,93 | 1 |
| [1057439-631-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-631-AG26) | 29-01-2026 | $4.839.968 | 69,39 | 1057439-458-COT26 | 21-01-2026 15:09 |  | 71,68 | 2 |
| [1057439-667-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-667-AG26) | 29-01-2026 | $1.136.260 | 16,29 | 1057439-453-COT26 | 21-01-2026 12:19 |  | 21,51 | 2 |
| [1057439-758-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-758-AG26) | 30-01-2026 | $4.839.968 | 69,39 | 1057439-519-COT26 | 27-01-2026 10:59 |  | 68,82 | 1 |
| [1057439-793-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-793-AG26) | 02-02-2026 | $4.389.386 | 63,06 | 1057439-252-COT26 | 15-01-2026 10:22 |  | 58,78 | 2 |
| [1057439-828-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-828-AG26) | 03-02-2026 | $6.793.432 | 97,59 | 1057439-618-COT26 | 30-01-2026 12:28 |  | 96,06 | 1 |
| [1057439-939-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-939-AG26) | 06-02-2026 | $1.286.723 | 18,48 | 1057439-722-COT26 | 03-02-2026 16:02 |  | 18,68 | 2 |
| [1057439-940-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-940-AG26) | 06-02-2026 | $6.782.536 | 97,43 | 1057439-729-COT26 | 03-02-2026 16:40 |  | 99,12 | 1 |
| [1057439-955-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-955-AG26) | 09-02-2026 | $5.241.950 | 75,30 | 1057439-743-COT26 | 04-02-2026 11:06 |  | 99,12 | 1 |
| [1057439-992-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-992-AG26) | 10-02-2026 | $6.793.432 | 97,59 | 1057439-755-COT26 | 05-02-2026 15:43 |  | 96,25 | 1 |
| [1057439-1045-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1045-AG26) | 11-02-2026 | $5.241.950 | 75,30 | 1057439-773-COT26 | 09-02-2026 10:26 | A | 99,12 | 1 |
| [1057439-1047-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1047-AG26) | 11-02-2026 | $5.241.950 | 75,30 | 1057439-774-COT26 | 09-02-2026 10:29 | A | 99,12 | 1 |
| [1057439-1198-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1198-AG26) | 17-02-2026 | $6.793.432 | 97,59 | 1057439-833-COT26 | 10-02-2026 12:49 |  | 96,25 | 1 |
| [1057439-1111-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1111-AG26) | 18-02-2026 | $3.660.416 | 52,58 | 1057439-826-COT26 | 10-02-2026 12:08 |  | 99,12 | 1 |
| [1057439-1216-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1216-AG26) | 18-02-2026 | $5.241.950 | 75,30 | 1057439-873-COT26 | 11-02-2026 10:57 | B | 99,12 | 1 |
| [1057439-1217-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1217-AG26) | 18-02-2026 | $5.241.950 | 75,30 | 1057439-874-COT26 | 11-02-2026 10:59 | B | 99,12 | 1 |
| [1057439-1293-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1293-AG26) | 20-02-2026 | $1.929.228 | 27,71 | 1057439-1038-COT26 | 18-02-2026 12:29 |  | 30,17 | 1 |
| [1057439-1294-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1294-AG26) | 20-02-2026 | $6.890.195 | 98,98 | 1057439-1037-COT26 | 18-02-2026 12:25 |  | 99,98 | 1 |
| [1057439-1377-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1377-AG26) | 27-02-2026 | $6.622.017 | 95,13 | 1057439-1022-COT26 | 18-02-2026 09:29 |  | 99,98 | 1 |
| [1057439-1441-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1441-AG26) | 27-02-2026 | $6.793.432 | 97,59 | 1057439-1239-COT26 | 25-02-2026 10:06 |  | 99,98 | 1 |
| [1057439-1446-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1446-AG26) | 27-02-2026 | $6.023.732 | 86,53 | 1057439-1033-COT26 | 18-02-2026 11:06 |  | 99,98 | 1 |
| [1057439-1516-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1516-AG26) | 03-03-2026 | $2.952.200 | 42,24 | 1057439-1059-COT26 | 18-02-2026 16:14 |  | 41,66 | 1 |
| [1057439-1550-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1550-AG26) | 04-03-2026 | $6.793.432 | 97,20 | 1057439-1283-COT26 | 02-03-2026 10:27 |  | 99,59 | 1 |
| [1057439-1589-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1589-AG26) | 06-03-2026 | $1.190.738 | 17,04 | 1057439-1078-COT26 | 19-02-2026 12:05 |  | 17,24 | 2 |
| [1057439-1676-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1676-AG26) | 10-03-2026 | $6.793.432 | 97,20 | 1057439-1417-COT26 | 06-03-2026 09:58 |  | 99,87 | 1 |
| [1057439-1684-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1684-AG26) | 11-03-2026 | $6.891.695 | 98,61 | 1057439-1049-COT26 | 18-02-2026 15:08 |  | 99,98 | 5 |
| [1057439-1774-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1774-AG26) | 16-03-2026 | $6.793.432 | 97,20 | 1057439-1488-COT26 | 12-03-2026 10:34 |  | 99,87 | 1 |
| [1057439-1916-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-1916-AG26) | 23-03-2026 | $6.793.432 | 97,20 | 1057439-1656-COT26 | 19-03-2026 10:03 |  | 99,87 | 1 |
| [1057439-2023-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-2023-AG26) | 25-03-2026 | $6.814.535 | 97,51 | 1057439-1742-COT26 | 23-03-2026 10:39 |  | 99,87 | 1 |
| [1057439-2081-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-2081-AG26) | 26-03-2026 | $2.272.519 | 32,52 | 1057439-1739-COT26 | 23-03-2026 10:30 |  | 32,91 | 1 |
| [1057439-2082-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-2082-AG26) | 26-03-2026 | $2.952.200 | 42,24 | 1057439-1734-COT26 | 23-03-2026 09:56 |  | 40,06 | 1 |
| [1057439-2115-AG26](http://www.mercadopublico.cl/PurchaseOrder/Modules/PO/DetailsPurchaseOrder.aspx?codigoOC=1057439-2115-AG26) | 27-03-2026 | $6.793.432 | 97,20 | 1057439-1816-COT26 | 25-03-2026 11:48 |  | 99,87 | 1 |

## 5. Qué revisar en cada caso

Ninguna de estas preguntas se responde con los datos publicados; todas requieren el expediente de la compra:

- Programación de la compra por etapas, fundada en el expediente.
- Entregas parciales previstas en las bases o en la cotización.
- Contingencia acreditada que explica compras sucesivas.
- Producto de proveedor único o compra por paciente, donde no había alternativa de agregación.
- Si el requerimiento se conocía completo antes de la primera cotización.
- Si el fundamento de cada orden explica por qué no se agregó la compra.
- Si cada cotización idéntica corresponde a un destino distinto (paciente, servicio, entrega) que justifique tramitarla por separado.

## 6. Casos con solicitudes idénticas el mismo día

Idénticas es el mayor número de cotizaciones iguales publicadas un mismo día; Oferentes, el máximo de proveedores que cotizó en una de ellas; Lectura, la de la sección 2.

| Caso | Score | Órdenes | Suma (UTM) | Fechas | Organismo | Proveedor | Producto principal | Idénticas | Oferentes | Lectura |
|---|---|---|---|---|---|---|---|---|---|---|
| `FRAG-C9B9695DCCF1` | 1,00 | 12 | 1.146 | 17-04-2025 | UNIVERSIDAD DE CHILE | TAKEDA CHILE SPA | Enzimas | 12 | 1 | con agravantes |
| `FRAG-909B63DB7429` | 0,79 | 14 | 1.126 | 20-08-2026 al 21-08-2026 | UNIVERSIDAD DE CHILE | ALCON LABORATORIOS CHILE LTDA | Kits de vitrectomía oftalmológica | 11 | 2 | con agravantes |
| `FRAG-FDA0193F523D` | 1,00 | 10 | 996 | 22-09-2026 al 23-09-2026 | UNIVERSIDAD DE CHILE | CENTRAL DE COMPRAS DEL EXTRASISTEMA S.A. | Láser quirúrgicos o accesorios | 10 | 1 | con agravantes |
| `FRAG-39ACDD7B6DEF` | 0,70 | 23 | 1.794 | 13-07-2026 al 30-07-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Laparoscopios o telescopios laparoscópicos | 10 | 2 | con agravantes |
| `FRAG-48AE4E7EF0AA` | 0,78 | 15 | 1.337 | 30-04-2025 al 15-05-2025 | UNIVERSIDAD DE CHILE | LIBRA CHILE S A | Albúmina humana | 9 | 3 | con agravantes |
| `FRAG-811406C36867` | 0,74 | 11 | 832 | 24-08-2026 al 26-08-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Laparoscopios o telescopios laparoscópicos | 8 | 3 | con agravantes |
| `FRAG-015FA6543158` | 0,72 | 8 | 485 | 11-04-2025 al 14-04-2025 | UNIVERSIDAD DE CHILE | MERCK SHARP & DOHME (I.A) LLC,AGENCIA EN CHILE | Clorhidrato de labetalol | 8 | 1 | con agravantes |
| `FRAG-CD16A779DD79` | 0,97 | 7 | 689 | 12-08-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | CSL Behring SpA | Albúmina humana | 7 | 2 | con agravantes |
| `FRAG-CD1A72CF03E6` | 0,97 | 7 | 646 | 21-11-2025 | Hospital Villarrica | EQUIPOS MÉDICOS CHILE SPA | Sondas quirúrgicas | 7 | 3 | con agravantes |
| `FRAG-2E58364E2A97` | 0,88 | 12 | 1.049 | 03-07-2026 al 09-07-2026 | UNIVERSIDAD DE CHILE | ALCON LABORATORIOS CHILE LTDA | Kits de vitrectomía oftalmológica | 7 | 1 | con agravantes |
| `FRAG-E663C748270B` | 0,70 | 18 | 1.106 | 18-11-2025 al 10-12-2025 | UNIVERSIDAD DE CHILE | MEDLINE CHILE SPA | Guantes quirúrgicos | 7 | 13 | con agravantes |
| `FRAG-E38D90E7CF38` | 0,97 | 13 | 1.226 | 02-07-2025 | UNIVERSIDAD DE CHILE | COMERCIAL LBF LIMITADA | Vendaje de espuma | 6 | 8 | con agravantes |
| `FRAG-E5217D9E8D75` | 0,97 | 7 | 661 | 14-07-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | INDUSTRIAL Y COMERCIAL BAXTER DE CHILE LTDA | Sevoflurano | 6 | 4 | con agravantes |
| `FRAG-C82A354A7022` | 0,96 | 6 | 591 | 05-08-2025 al 08-08-2025 | UNIVERSIDAD DE CHILE | LIBRA CHILE S A | Albúmina humana | 6 | 3 | con agravantes |
| `FRAG-30FD51DDF58F` | 0,96 | 6 | 582 | 08-04-2026 | UNIVERSIDAD DE CHILE | PFIZER CHILE S.A. | Ceftazidima | 6 | 1 | con agravantes |
| `FRAG-0401231A1A97` | 0,96 | 6 | 554 | 23-06-2025 | UNIVERSIDAD DE CHILE | LIBRA CHILE S A | Inmunoglobulina G (IgG) | 6 | 3 | con agravantes |
| `FRAG-3666EC3CCA24` | 0,90 | 7 | 689 | 03-04-2025 al 08-04-2025 | UNIVERSIDAD DE CHILE | CELLTRION HEALTHCARE CHILE SPA | Alemtuzumab | 6 | 1 | con agravantes |
| `FRAG-81AD8D32C3AD` | 0,73 | 8 | 539 | 30-04-2026 | UNIVERSIDAD DE CHILE | JOHNSON Y JOHNSON DE CHILE S A | Clorhidrato de labetalol | 6 | 2 | con agravantes |
| `FRAG-2DE9E2339B26` | 0,94 | 5 | 497 | 14-07-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | GRIFOLS CHILE S A | Albúmina humana | 5 | 3 | con agravantes |
| `FRAG-9769D0356F1D` | 0,94 | 5 | 493 | 17-06-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | GRIFOLS CHILE S A | Albúmina humana | 5 | 2 | con agravantes |
| `FRAG-398D6A0C3290` | 0,93 | 5 | 481 | 21-08-2026 al 24-08-2026 | UNIVERSIDAD DE CHILE | LIFEMED SOLUTIONS SPA | Catéteres intravenosos periféricos para uso general | 5 | 6 | con agravantes |
| `FRAG-D9D4278061DB` | 0,93 | 5 | 478 | 20-08-2026 | UNIVERSIDAD DE CHILE | PATOTECH SPA | Reactivos o soluciones químicos | 5 | 2 | con agravantes |
| `FRAG-8B693C25C377` | 0,89 | 7 | 688 | 11-06-2025 al 17-06-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | Fresenius Kabi Chile Ltda. | Soluciones de nutrición o de nutrición parenteral total (NPT) | 5 | 2 | con agravantes |
| `FRAG-1EB126A2A6D9` | 0,87 | 5 | 468 | 05-03-2025 al 10-03-2025 | UNIVERSIDAD DE CHILE | LIBRA CHILE S A | Albúmina humana | 5 | 1 | con agravantes |
| `FRAG-4DD04171EF36` | 0,82 | 6 | 489 | 14-03-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | Fresenius Kabi Chile Ltda. | Soluciones de nutrición o de nutrición parenteral total (NPT) | 5 | 1 | con agravantes |
| `FRAG-EDA99266ED71` | 0,79 | 8 | 798 | 12-03-2025 al 21-03-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | INFAR SPA | Dosificadores de medicamentos y pastillas o accesorios | 5 | 1 | con agravantes |
| `FRAG-E0FB1886B7FD` | 0,68 | 9 | 692 | 19-01-2026 al 23-01-2026 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | LABORATORIO BIOTOSCANA FARMA SPA | Dosificadores de medicamentos y pastillas o accesorios | 5 | 2 | con agravantes |
| `FRAG-5DECEDCB7C3D` | 0,62 | 5 | 381 | 18-07-2025 | UNIVERSIDAD DE CHILE | JOHNSON Y JOHNSON DE CHILE S A | Clorhidrato de labetalol | 5 | 1 | con agravantes |
| `FRAG-1B4CCE4691F8` | 0,61 | 5 | 373 | 14-09-2026 | UNIVERSIDAD DE CHILE | AstraZeneca | Clorhidrato de labetalol | 5 | 2 | con agravantes |
| `FRAG-A6B5BF000BD3` | 0,87 | 4 | 397 | 17-04-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | Fresenius Kabi Chile Ltda. | Propofol | 4 | 2 | con agravantes |
| `FRAG-66E4856C01A4` | 0,87 | 4 | 397 | 21-10-2025 | UNIVERSIDAD DE CHILE | B BRAUN MEDICAL SPA | Catéteres arteriales o intravenosos pediátricos, de microflujo o de vena del pericráneo | 4 | 7 | con agravantes |
| `FRAG-5D18F411C606` | 0,87 | 4 | 392 | 18-03-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | THEA PHARMA SPA | Hialuronato sódico | 4 | 7 | con agravantes |
| `FRAG-6693F0F9655B` | 0,87 | 4 | 392 | 17-03-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | TAKEDA CHILE SPA | Albúmina humana | 4 | 4 | con agravantes |
| `FRAG-D76F9E1BB393` | 0,86 | 4 | 391 | 13-11-2025 | UNIVERSIDAD DE CHILE | JOHNSON Y JOHNSON DE CHILE S A | Clorhidrato de labetalol | 4 | 1 | con agravantes |
| `FRAG-CF574C536619` | 0,86 | 4 | 389 | 14-01-2026 al 21-01-2026 | UNIVERSIDAD DE CHILE | PFIZER CHILE S.A. | Ceftazidima | 4 | 2 | con agravantes |
| `FRAG-0C7B95C8A560` | 0,86 | 4 | 385 | 03-07-2026 | UNIVERSIDAD DE CHILE | LIFEMED SOLUTIONS SPA | Catéteres intravenosos periféricos para uso general | 4 | 4 | con agravantes |
| `FRAG-C31261890920` | 0,86 | 4 | 385 | 02-09-2026 | UNIVERSIDAD DE CHILE | INDUSTRIAL Y COMERCIAL BAXTER DE CHILE LTDA | Hemostáticos de colágeno o colágeno microfibrilar | 4 | 1 | con agravantes |
| `FRAG-1A32D106B3A5` | 0,86 | 4 | 384 | 19-05-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | SOCIEDAD FARMACEUTICA BULFOR LTDA | Preparado laxante de polietilenglicol | 4 | 6 | con agravantes |
| `FRAG-B1E1E866B8F7` | 0,86 | 4 | 379 | 13-05-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | INDUSTRIAL Y COMERCIAL BAXTER DE CHILE LTDA | Sevoflurano | 4 | 3 | con agravantes |
| `FRAG-56D6FE898946` | 0,86 | 4 | 379 | 17-06-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | INDUSTRIAL Y COMERCIAL BAXTER DE CHILE LTDA | Combinación acetaminofeno y ácido acetil salicílico | 4 | 3 | con agravantes |
| `FRAG-EEFCD4E9B81E` | 0,85 | 4 | 372 | 21-04-2025 | UNIVERSIDAD DE CHILE | LIBRA CHILE S A | Inmunoglobulina G (IgG) | 4 | 3 | con agravantes |
| `FRAG-22537816CDE7` | 0,85 | 4 | 367 | 10-01-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | SANDOZ CHILE SPA | Combinación acetaminofeno y ácido acetil salicílico | 4 | 4 | con agravantes |
| `FRAG-8A8882550C95` | 0,85 | 4 | 366 | 06-03-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Abrazaderas, pinzas o fórceps quirúrgicos, o accesorios | 4 | 1 | con agravantes |
| `FRAG-12A0C95D70A7` | 0,85 | 4 | 365 | 19-03-2025 | UNIVERSIDAD DE CHILE | MERCK SHARP & DOHME (I.A) LLC,AGENCIA EN CHILE | Clorhidrato de labetalol | 4 | 2 | con agravantes |
| `FRAG-D5BB6A7E3C0D` | 0,80 | 4 | 380 | 01-09-2026 al 03-09-2026 | UNIVERSIDAD DE CHILE | GUERBET CHILE LTDA.( EX MALLICKRODT CHILE LTDA) | Equipo de desinfección por rayos ultravioleta | 4 | 4 | con agravantes |
| `FRAG-021F71E2E5F3` | 0,78 | 5 | 447 | 09-04-2025 al 11-04-2025 | UNIVERSIDAD DE CHILE | Dispositivos Médicos S.p.A | Cánulas o accesorios para catéteres intravenosos o arteriales | 4 | 4 | con agravantes |
| `FRAG-13E64685E44F` | 0,78 | 10 | 672 | 30-05-2025 al 13-06-2025 | HOSPITAL COMPLEJO ASISTENCIAL PADRE LAS CASAS | BIOMERIEUX CHILE SPA | Unidades de laboratorio | 4 | 1 | con agravantes |
| `FRAG-E8F57A379C0F` | 0,77 | 5 | 436 | 07-05-2026 al 14-05-2026 | UNIVERSIDAD DE CHILE | B BRAUN MEDICAL SPA | Fresas quirúrgicas o sus accesorios | 4 | 1 | con agravantes |
| `FRAG-BC32D4E0E993` | 0,74 | 9 | 590 | 05-05-2026 al 13-05-2026 | UNIVERSIDAD DE CHILE | ALCON LABORATORIOS CHILE LTDA | Kits de vitrectomía oftalmológica | 4 | 6 | con agravantes |
| `FRAG-527A854499D2` | 0,74 | 4 | 391 | 20-05-2026 al 26-05-2026 | UNIVERSIDAD DE CHILE | LIFEMED SOLUTIONS SPA | Catéteres intravenosos periféricos para uso general | 4 | 7 | con agravantes |
| `FRAG-E5A83C6B9397` | 0,73 | 8 | 476 | 13-02-2025 al 19-02-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | PFIZER CHILE S.A. | Dosificadores de medicamentos y pastillas o accesorios | 4 | 4 | con agravantes |
| `FRAG-D497F9DC554D` | 0,72 | 23 | 1.641 | 16-02-2026 al 06-03-2026 | UNIVERSIDAD DE CHILE | COMERCIALIZADORA TERUMO CHILE LIMITADA | Servicios quirúrgicos | 4 | 2 | con agravantes |
| `FRAG-9B4288737C80` | 0,70 | 10 | 800 | 08-08-2025 | HOSPITAL PADRE ALBERTO HURTADO | JOHNSON Y JOHNSON DE CHILE S A | Dispositivos de sujeción protésica o accesorios | 4 | 1 | con agravantes |
| `FRAG-3D262F9B86D6` | 0,63 | 6 | 466 | 29-10-2025 al 30-10-2025 | UNIVERSIDAD DE CHILE | COMERCIALIZADORA TERUMO CHILE LIMITADA | Juegos o catéteres introductores vasculares intervencionales o diagnósticos | 4 | 2 | con agravantes |
| `FRAG-3E1F81491E50` | 0,61 | 6 | 447 | 13-05-2026 al 15-05-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Laparoscopios o telescopios laparoscópicos | 4 | 2 | con agravantes |
| `FRAG-B9EC296608D2` | 1,00 | 12 | 1.139 | 17-06-2025 al 23-06-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Grapadoras para cierre de piel | 3 | 3 | con agravantes |
| `FRAG-682CAF5ED106` | 0,83 | 5 | 447 | 26-05-2025 | UNIVERSIDAD DE CHILE | LIBRA CHILE S A | Inmunoglobulina G (IgG) | 3 | 3 | con agravantes |
| `FRAG-0265BCC2A705` | 0,81 | 4 | 397 | 24-02-2026 al 27-02-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | GRIFOLS CHILE S A | Albúmina humana | 3 | 2 | con agravantes |
| `FRAG-0511FE7BB83E` | 0,80 | 4 | 387 | 07-01-2026 al 13-01-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Pinzas quirúrgicas | 3 | 1 | con agravantes |
| `FRAG-47F19467CED4` | 0,80 | 13 | 1.166 | 30-03-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | FRIMED SPA | Catéteres de línea arterial | 3 | 2 | con agravantes |
| `FRAG-57DEECF5A554` | 0,80 | 3 | 297 | 11-02-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | THEA PHARMA SPA | Lágrimas artificiales | 3 | 3 | con agravantes |
| `FRAG-1D48B21B5A89` | 0,79 | 3 | 295 | 30-06-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | LABORATORIOS ANDROMACO S.A. | Capsaicina | 3 | 1 | con agravantes |
| `FRAG-F7094CBE3EB9` | 0,79 | 3 | 294 | 07-03-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | THEA PHARMA SPA | Hialuronato sódico | 3 | 4 | con agravantes |
| `FRAG-659AAC1B8704` | 0,79 | 3 | 293 | 15-05-2026 | UNIVERSIDAD DE CHILE | INDUSTRIAL Y COMERCIAL BAXTER DE CHILE LTDA | Hemostáticos de colágeno o colágeno microfibrilar | 3 | 1 | con agravantes |
| `FRAG-750170B89BFC` | 0,79 | 3 | 293 | 12-08-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | GRIFOLS CHILE S A | Albúmina humana | 3 | 3 | con agravantes |
| `FRAG-5D3EBBE48997` | 0,79 | 3 | 291 | 14-07-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | Laboratorio Aconfar Chile ltda. | Heparina sódica | 3 | 4 | con agravantes |
| `FRAG-986E984EDDAE` | 0,79 | 3 | 290 | 18-08-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | SANOFI-AVENTIS DE CHILE S.A. | Insulina | 3 | 3 | con agravantes |
| `FRAG-1228F06124EA` | 0,79 | 3 | 289 | 18-02-2025 | UNIVERSIDAD DE CHILE | HOSPITALIA PRODUCTOS MEDICOS LTDA | Gluconato de clorhexidina | 3 | 1 | con agravantes |
| `FRAG-00D9E0D29EC2` | 0,79 | 3 | 289 | 13-07-2026 | UNIVERSIDAD DE CHILE | PRODUCTOS MEDICOS PROMEDON CHILE S A | Juegos de instrumentos quirúrgicos urológicos | 3 | 5 | con agravantes |
| `FRAG-D5EF121F5BAB` | 0,79 | 11 | 898 | 01-04-2026 al 17-04-2026 | HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR | COMERCIAL MEDTRONIC CHILE LTDA | Dispositivos endoscópicos de sutura | 3 | 4 | con agravantes |
| `FRAG-FF20067FE9FD` | 0,79 | 3 | 281 | 29-10-2025 | UNIVERSIDAD DE CHILE | COMERCIAL LBF LIMITADA | Bastoncillos, esponjas o apósitos de gasa quirúrgicos para laparotomía o especialidades detectables por rayos X | 3 | 7 | con agravantes |
| `FRAG-749053938582` | 0,78 | 3 | 278 | 14-05-2025 | UNIVERSIDAD DE CHILE | LIBRA CHILE S A | Inmunoglobulina G (IgG) | 3 | 3 | con agravantes |
| `FRAG-5578AF2BB8CB` | 0,78 | 3 | 274 | 27-08-2026 | UNIVERSIDAD DE CHILE | GUERBET CHILE LTDA.( EX MALLICKRODT CHILE LTDA) | Generadores de rayos X | 3 | 2 | con agravantes |
| `FRAG-6DBB25883E60` | 0,78 | 3 | 271 | 24-07-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | GADOR LIMITADA | Anfotericina B | 3 | 2 | con agravantes |
| `FRAG-4D2251430D72` | 0,77 | 7 | 660 | 16-05-2025 al 02-06-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | GRIFOLS CHILE S A | Albúmina humana | 3 | 1 | con agravantes |
| `FRAG-91BF29F54644` | 0,74 | 4 | 389 | 18-02-2025 al 26-02-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | COMERCIALIZADORA TERUMO CHILE LIMITADA | Juegos o catéteres introductores vasculares intervencionales o diagnósticos | 3 | 3 | con agravantes |
| `FRAG-963B7D3167B2` | 0,74 | 5 | 410 | 16-06-2026 | UNIVERSIDAD DE CHILE | JOHNSON Y JOHNSON DE CHILE S A | Clorhidrato de labetalol | 3 | 1 | con agravantes |
| `FRAG-B735A7A56B09` | 0,71 | 3 | 299 | 22-07-2026 al 23-07-2026 | UNIVERSIDAD DE CHILE | i-SENS Chile SPA | Analizadores de glucosa | 3 | 3 | con agravantes |
| `FRAG-E2DA0EF651E5` | 0,71 | 27 | 1.661 | 17-08-2026 al 26-08-2026 | UNIVERSIDAD DE CHILE | BIOMERIEUX CHILE SPA | Reactivos o soluciones químicos | 3 | 1 | con agravantes |
| `FRAG-3FE58E947533` | 0,71 | 3 | 298 | 23-01-2025 al 27-01-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | MUNNICH PHARMA MEDICAL SPA | Lágrimas artificiales | 3 | 4 | con agravantes |
| `FRAG-4A7AA867C870` | 0,71 | 3 | 297 | 12-03-2026 al 17-03-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | NOVA LEBEN PHARMA SPA | Preparado laxante de polietilenglicol | 3 | 6 | con agravantes |
| `FRAG-E4CC22B32383` | 0,71 | 3 | 289 | 17-09-2026 al 24-09-2026 | UNIVERSIDAD DE CHILE | INDUSTRIAL Y COMERCIAL BAXTER DE CHILE LTDA | Hemostáticos de colágeno o colágeno microfibrilar | 3 | 1 | con agravantes |
| `FRAG-857F0D37C324` | 0,70 | 4 | 394 | 03-07-2025 al 15-07-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | SANOFI-AVENTIS DE CHILE S.A. | Insulina | 3 | 2 | con agravantes |
| `FRAG-0EC514292150` | 0,70 | 3 | 283 | 06-05-2026 al 11-05-2026 | UNIVERSIDAD DE CHILE | Gabriel | Generadores de rayos X | 3 | 2 | con agravantes |
| `FRAG-EA48F0013B6A` | 0,70 | 4 | 351 | 14-08-2026 | HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR | COMERCIAL MEDTRONIC CHILE LTDA | Dispositivos endoscópicos de sutura | 3 | 1 | con agravantes |
| `FRAG-FF31B6A5F8A4` | 0,69 | 5 | 485 | 07-04-2026 al 13-04-2026 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | Alpha Pharma Chile | Fluorouracilo | 3 | 4 | con agravantes |
| `FRAG-E24DC4E23D32` | 0,67 | 7 | 580 | 10-04-2025 al 29-04-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Grapadoras para cierre de piel | 3 | 1 | con agravantes |
| `FRAG-8AAAB33EDC7E` | 0,66 | 7 | 497 | 26-06-2025 | UNIVERSIDAD DE CHILE | VANTIVE LABORATORIOS LIMITADA | Unidades de diálisis peritoneal | 3 | 2 | con agravantes |
| `FRAG-EC38BB38531F` | 0,66 | 4 | 324 | 26-03-2026 al 02-04-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | Pulsar Medical | Catéteres de línea arterial | 3 | 3 | con agravantes |
| `FRAG-3D4B1D10E993` | 0,66 | 4 | 323 | 08-01-2026 al 15-01-2026 | UNIVERSIDAD DE CHILE | LIFEMED SOLUTIONS SPA | Catéteres intravenosos periféricos para uso general | 3 | 8 | con agravantes |
| `FRAG-51C3B6A273C5` | 0,66 | 5 | 440 | 19-06-2025 al 23-06-2025 | UNIVERSIDAD DE CHILE | LIBRA CHILE S A | Albúmina humana | 3 | 2 | con agravantes |
| `FRAG-A3B649113E9C` | 0,65 | 11 | 623 | 17-09-2026 al 23-09-2026 | UNIVERSIDAD DE CHILE | B BRAUN MEDICAL SPA | Fresas quirúrgicas o sus accesorios | 3 | 3 | con agravantes |
| `FRAG-90C38ADC7FED` | 0,64 | 4 | 297 | 31-12-2025 al 06-01-2026 | UNIVERSIDAD DE CHILE | VANTIVE LABORATORIOS LIMITADA | Unidades de diálisis peritoneal | 3 | 1 | con agravantes |
| `FRAG-969CC1569DCC` | 0,64 | 197 | 9.399 | 12-03-2026 al 07-09-2026 | UNIVERSIDAD DE CHILE | ARENYS MED S.A. | Servicios quirúrgicos | 3 | 1 | con agravantes |
| `FRAG-BBFDCAC8EE0C` | 0,61 | 7 | 415 | 17-02-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | NOVARTIS CHILE S A | Ciclosporina | 3 | 3 | con agravantes |
| `FRAG-92D7478352C6` | 0,86 | 4 | 387 | 19-01-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | TAKEDA CHILE SPA | Albúmina humana | 2 | 3 | con agravantes |
| `FRAG-796E7392DD37` | 0,81 | 5 | 446 | 09-10-2025 al 10-10-2025 | UNIVERSIDAD DE CHILE | JOHNSON Y JOHNSON DE CHILE S A | Clorhidrato de labetalol | 2 | 2 | con agravantes |
| `FRAG-1ABC2943B90E` | 0,80 | 5 | 480 | 04-07-2025 al 15-07-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | NOVOFARMA SERVICE S A | Valsartan | 2 | 2 | con agravantes |
| `FRAG-0875C9350B88` | 0,79 | 3 | 282 | 18-08-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | SANDOZ CHILE SPA | Combinación acetaminofeno y ácido acetil salicílico | 2 | 2 | con agravantes |
| `FRAG-11BC7B23D2C3` | 0,78 | 7 | 650 | 05-09-2025 al 15-09-2025 | UNIVERSIDAD DE CHILE | LIFEMED SOLUTIONS SPA | Catéteres intravenosos periféricos para uso general | 2 | 8 | con agravantes |
| `FRAG-A7B89E630A35` | 0,76 | 6 | 496 | 23-09-2026 al 01-10-2026 | UNIVERSIDAD DE CHILE | Fresenius Kabi Chile Ltda. | Propofol | 2 | 3 | con agravantes |
| `FRAG-507C1395A4BE` | 0,75 | 15 | 1.271 | 02-06-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | FRIMED SPA | Catéteres intravenosos periféricos para uso general | 2 | 1 | con agravantes |
| `FRAG-A1E020A18516` | 0,74 | 3 | 287 | 08-04-2025 | SERVICIO DE SALUD DEL MAULE HOSPITAL DE CURICO | ABBOTT LABORATORIES DE CHILE LTDA | Juegos o catéteres introductores vasculares intervencionales o diagnósticos | 2 | 2 | con agravantes |
| `FRAG-9E6FB742B522` | 0,73 | 8 | 631 | 01-08-2025 al 18-08-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | COMERCIAL LBF LIMITADA | Vendajes de apósitos | 2 | 2 | con agravantes |
| `FRAG-35EDDF9685F4` | 0,73 | 4 | 378 | 21-01-2025 al 28-01-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | MEDICINA TECNICA LTDA | Agujas de biopsia | 2 | 2 | con agravantes |
| `FRAG-0C377E40D265` | 0,72 | 2 | 200 | 26-03-2026 | SUPERINTENDENCIA DE PENSIONES | Asekorp Servicios de Mantencion Ltda | Servicios de limpieza de edificios | 2 | 3 | con agravantes |
| `FRAG-E34BC5DF6002` | 0,72 | 2 | 200 | 14-07-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | Fresenius Kabi Chile Ltda. | Propofol | 2 | 1 | con agravantes |
| `FRAG-6CC01167E753` | 0,72 | 2 | 199 | 03-07-2025 | UNIVERSIDAD DE CHILE | GUERBET CHILE LTDA.( EX MALLICKRODT CHILE LTDA) | Equipo de desinfección por rayos ultravioleta | 2 | 2 | con agravantes |
| `FRAG-59ABDD23AB42` | 0,72 | 2 | 199 | 23-01-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | HSE PHARMA SPA | Combinación acetaminofeno y ácido acetil salicílico | 2 | 6 | con agravantes |
| `FRAG-1CA14330DEDE` | 0,72 | 2 | 199 | 21-09-2026 | UNIVERSIDAD DE CHILE | i-SENS Chile SPA | Monitores o medidores de glucosa | 2 | 3 | con agravantes |
| `FRAG-9911F1A5E003` | 0,72 | 2 | 199 | 23-04-2025 | SERVICIO NACIONAL DE PROTECCIÓN ESPECIALIZADA A LA NIÑEZ Y ADOLESCENCI | Consultora Aprender a Crecer Limitada | Servicios Audio Visuales | 2 | 6 | con agravantes |
| `FRAG-03AAEEF0B3B5` | 0,72 | 2 | 199 | 24-04-2025 | UNIVERSIDAD DE CHILE | B BRAUN MEDICAL SPA | Cánulas o accesorios para catéteres intravenosos o arteriales | 2 | 2 | con agravantes |
| `FRAG-6C5CF4142424` | 0,72 | 2 | 199 | 23-04-2025 | UNIVERSIDAD DE CHILE | B BRAUN MEDICAL SPA | Catéteres intravenosos periféricos para uso general | 2 | 2 | con agravantes |
| `FRAG-8F19483A2CA9` | 0,72 | 2 | 199 | 23-04-2025 | UNIVERSIDAD DE CHILE | B BRAUN MEDICAL SPA | Catéteres de línea arterial | 2 | 2 | con agravantes |
| `FRAG-83CF535C471A` | 0,72 | 2 | 199 | 05-05-2025 | UNIVERSIDAD DE CHILE | ASSERCA CHILE SPA | Equipos de administración de la transfusión de sangre | 2 | 5 | con agravantes |
| `FRAG-9BC9F2868D87` | 0,72 | 2 | 199 | 25-07-2025 | UNIVERSIDAD DE CHILE | PV EQUIP  SA | Sets o kits de anestesia | 2 | 1 | con agravantes |
| `FRAG-C15C4D463B84` | 0,72 | 2 | 199 | 12-01-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | LIBRA CHILE S A | Albúmina humana | 2 | 2 | con agravantes |
| `FRAG-AE2D0092C4A8` | 0,72 | 2 | 199 | 12-03-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | DROGUERÍA ACONCAGUA SPA | Hialuronato sódico | 2 | 4 | con agravantes |
| `FRAG-0B9D52A7290F` | 0,72 | 2 | 198 | 23-06-2025 | UNIVERSIDAD DE CHILE | EQUIPOS MÉDICOS CHILE SPA | Unidad de drenaje de la cavidad pleural o accesorios | 2 | 1 | con agravantes |
| `FRAG-3E016057652F` | 0,72 | 2 | 198 | 18-03-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | PFIZER CHILE S.A. | Combinación acetaminofeno y ácido acetil salicílico | 2 | 1 | con agravantes |
| `FRAG-A822EE8056C9` | 0,72 | 2 | 197 | 30-09-2026 | UNIVERSIDAD DE CHILE | IMPORTADORA Y EXPORTADORA CAMIR SPA | Globos de Angioplastia | 2 | 1 | con agravantes |
| `FRAG-FF827532CF1B` | 0,72 | 2 | 197 | 06-04-2026 | UNIVERSIDAD DE CHILE | INDUSTRIAL Y COMERCIAL BAXTER DE CHILE LTDA | Solución de Ringer lactado | 2 | 1 | con agravantes |
| `FRAG-7FAF191898B1` | 0,72 | 2 | 197 | 18-02-2025 | Hospital Villarrica | B BRAUN MEDICAL SPA | Sets de esterilización | 2 | 3 | con agravantes |
| `FRAG-DC570D2A9064` | 0,72 | 2 | 197 | 14-03-2025 | UNIVERSIDAD DE CHILE | PV EQUIP  SA | Sets o kits de anestesia | 2 | 1 | con agravantes |
| `FRAG-4A3CEBB5979C` | 0,72 | 2 | 197 | 05-06-2025 | UNIVERSIDAD DE CHILE | CSL Behring SpA | Globulinas o factores antihemofílicos | 2 | 1 | con agravantes |
| `FRAG-2208FE899D4E` | 0,72 | 8 | 685 | 07-07-2025 al 24-07-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | JOHNSON Y JOHNSON DE CHILE S A | Grapadoras para uso interno | 2 | 1 | con agravantes |
| `FRAG-64124841E132` | 0,72 | 2 | 196 | 06-08-2026 | UNIVERSIDAD DE CHILE | SUR MEDICAL SPA | Agujas de punción, revestimientos, obturadores o cánulas para endoscopia, o bandejas de procedimiento, kits o productos relacionados | 2 | 2 | con agravantes |
| `FRAG-FD87C0E3B7DD` | 0,72 | 2 | 195 | 08-04-2026 | UNIVERSIDAD DE CHILE | PRODUCTOS MEDICOS PROMEDON CHILE S A | Juegos de instrumentos quirúrgicos urológicos | 2 | 1 | con agravantes |
| `FRAG-7D63E4037D94` | 0,72 | 2 | 195 | 11-05-2026 | UNIVERSIDAD DE CHILE | LIFEMED SOLUTIONS SPA | Catéteres intravenosos periféricos para uso general | 2 | 5 | con agravantes |
| `FRAG-E4204855C014` | 0,72 | 2 | 194 | 17-02-2026 | UNIVERSIDAD DE CHILE | SCM PHARMA SPA | Bastoncillos, esponjas o apósitos de gasa quirúrgicos para laparotomía o especialidades detectables por rayos X | 2 | 9 | con agravantes |
| `FRAG-E149E95436B2` | 0,72 | 2 | 194 | 26-03-2026 | UNIVERSIDAD DE CHILE | PFIZER CHILE S.A. | Ceftazidima | 2 | 1 | con agravantes |
| `FRAG-CC8690F2FC81` | 0,72 | 2 | 194 | 03-10-2025 | UNIVERSIDAD DE CHILE | Juan José | Acetato de caspofungina | 2 | 3 | con agravantes |
| `FRAG-E4F25882AB68` | 0,72 | 2 | 194 | 25-06-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | SANDOZ CHILE SPA | Productos veterinarios del sistema genito-urinario, sexuales u hormonales | 2 | 2 | con agravantes |
| `FRAG-2103A26525A4` | 0,72 | 2 | 194 | 20-03-2026 | HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR | COMERCIAL MEDTRONIC CHILE LTDA | Dispositivos endoscópicos de sutura | 2 | 8 | con agravantes |
| `FRAG-5CC75F702DC2` | 0,72 | 2 | 193 | 03-06-2025 | I MUNICIPALIDAD DE COYHAIQUE | HÉCTOR MAURICIO FERNÁNDEZ ANDRADE | Recolección, destrucción, transformación o eliminación de basuras | 2 | 3 | con agravantes |
| `FRAG-4B885A4EE487` | 0,72 | 2 | 193 | 11-05-2025 | UNIVERSIDAD DE CHILE | LIFEMED SOLUTIONS SPA | Catéteres intravenosos periféricos para uso general | 2 | 4 | con agravantes |
| `FRAG-1107F8DBF984` | 0,72 | 2 | 192 | 11-12-2025 | SERVICIO SALUD OCCIDENTE HOSPITAL DR FELIX BULNES CERDA | SPRG SPA | Posicionadores o sujetadores de instrumento o endoscopio | 2 | 3 | con agravantes |
| `FRAG-1C740D2A3045` | 0,72 | 2 | 191 | 28-07-2026 | UNIVERSIDAD DE CHILE | PATOTECH SPA | Reactivos o soluciones químicos | 2 | 1 | con agravantes |
| `FRAG-333BDC78D254` | 0,72 | 2 | 191 | 21-11-2025 | Hospital Villarrica | B BRAUN MEDICAL SPA | Agujas para anestesia | 2 | 2 | con agravantes |
| `FRAG-B04FB7637A8A` | 0,72 | 2 | 191 | 17-03-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | SANDOZ CHILE SPA | Combinación acetaminofeno y ácido acetil salicílico | 2 | 2 | con agravantes |
| `FRAG-072DE81D92DA` | 0,72 | 2 | 191 | 07-10-2026 | UNIVERSIDAD DE CHILE | ABBVIE PRODUCTOS FARMACEUTICOS LIMITADA | Clorhidrato de labetalol | 2 | 2 | con agravantes |
| `FRAG-30232F18EFC4` | 0,72 | 2 | 190 | 15-04-2025 | UNIVERSIDAD DE CHILE | B BRAUN MEDICAL SPA | Soluciones ‘dialsate’ de hemodiálisis | 2 | 1 | con agravantes |
| `FRAG-7E4CE301988D` | 0,72 | 2 | 190 | 23-12-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | ALCON LABORATORIOS CHILE LTDA | Accesorios oftalmológicos para retinoscopia | 2 | 2 | con agravantes |
| `FRAG-14E288D5F295` | 0,72 | 2 | 189 | 15-05-2025 | UNIVERSIDAD DE CHILE | B BRAUN MEDICAL SPA | Soluciones ‘dialsate’ de hemodiálisis | 2 | 2 | con agravantes |
| `FRAG-7FFA5F90135E` | 0,72 | 2 | 189 | 28-05-2025 | UNIVERSIDAD DE CHILE | PRODUCTOS MÉDICOS Y TECNOLÓGICOS NMS SPA | Posicionadores o sujetadores de instrumento o endoscopio | 2 | 2 | con agravantes |
| `FRAG-CE5DADE3A5B9` | 0,72 | 2 | 188 | 14-07-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | HSE PHARMA SPA | Combinación acetaminofeno y ácido acetil salicílico | 2 | 4 | con agravantes |
| `FRAG-2887C27B9973` | 0,72 | 2 | 188 | 27-04-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | LABORATORIO FLEX PHARMA CHILE LIMITADA | Combinación acetaminofeno y ácido acetil salicílico | 2 | 5 | con agravantes |
| `FRAG-5581E84547D0` | 0,72 | 2 | 187 | 26-11-2025 | UNIVERSIDAD DE CHILE | HOSPITALIA PRODUCTOS MEDICOS LTDA | Gluconato de clorhexidina | 2 | 2 | con agravantes |
| `FRAG-F26CE42587F0` | 0,71 | 2 | 186 | 09-01-2026 | UNIVERSIDAD DE CHILE | HOSPITALIA PRODUCTOS MEDICOS LTDA | Gluconato de clorhexidina | 2 | 3 | con agravantes |
| `FRAG-DCDF74F846DD` | 0,71 | 2 | 186 | 10-02-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | LABORATORIO CHILE S A | Mofetil micofenolato | 2 | 2 | con agravantes |
| `FRAG-31B5D5E8EF6A` | 0,71 | 2 | 186 | 23-10-2025 | SERVICIO DE SALUD DEL MAULE HOSPITAL DE LINARES | B BRAUN MEDICAL SPA | Grapadoras para cierre de piel | 2 | 4 | con agravantes |
| `FRAG-B67934191A45` | 0,71 | 2 | 185 | 14-08-2025 | UNIVERSIDAD DE CHILE | LIBRA CHILE S A | Inmunoglobulina G (IgG) | 2 | 3 | con agravantes |
| `FRAG-205C3F453586` | 0,71 | 2 | 185 | 30-05-2025 | UNIVERSIDAD DE CHILE | DISTRIBUIDORA QUALIMED LIMITADA | Clorhidrato de labetalol | 2 | 1 | con agravantes |
| `FRAG-55D98CB87C68` | 0,71 | 2 | 185 | 18-02-2026 | UNIVERSIDAD DE CHILE | i-SENS Chile SPA | Analizadores de glucosa | 2 | 1 | con agravantes |
| `FRAG-DA80720BFC46` | 0,71 | 2 | 184 | 12-01-2026 | UNIVERSIDAD DE CHILE | SOC COMERCIALIZADORA Y DISTRIBUIDORA DE PRODUCTOS DE SALUD Y CIENCIA V | Vendas y cintas rígidas ortopédicas | 2 | 10 | con agravantes |
| `FRAG-2E14444FAC7A` | 0,71 | 2 | 183 | 04-04-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | JOHNSON Y JOHNSON DE CHILE S A | Dispositivos de sutura quirúrgica | 2 | 2 | con agravantes |
| `FRAG-6A67FCD682E6` | 0,71 | 2 | 182 | 14-05-2026 | UNIVERSIDAD DE CHILE | LIVANOVA CHILE SPA | Oxigenadores de perfusión o accesorios | 2 | 2 | con agravantes |
| `FRAG-6B2B69C97E1A` | 0,71 | 2 | 181 | 03-09-2025 | UNIVERSIDAD DE CHILE | MERCK S A | Clorhidrato de labetalol | 2 | 1 | con agravantes |
| `FRAG-CCB3FCA6A8F4` | 0,71 | 2 | 181 | 28-11-2025 | UNIVERSIDAD DE CHILE | Dispositivos Médicos S.p.A | Catéteres de línea arterial | 2 | 7 | con agravantes |
| `FRAG-EEBDDFD91E66` | 0,71 | 19 | 1.345 | 30-03-2026 al 30-04-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Servicios quirúrgicos | 2 | 2 | con agravantes |
| `FRAG-5A9EFC85E4E2` | 0,71 | 3 | 286 | 21-04-2026 al 27-04-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | MERCK SHARP & DOHME (I.A) LLC,AGENCIA EN CHILE | Combinación acetaminofeno y ácido acetil salicílico | 2 | 1 | con agravantes |
| `FRAG-D66F61CB9E5E` | 0,70 | 5 | 412 | 11-06-2025 | CORP MUNICIP ANCUD PARA LA EDUCAC SALUD | Centro Médico y Diagnóstico Huaihuén | Exámenes médicos | 2 | 2 | con agravantes |
| `FRAG-4BF384AD57D6` | 0,70 | 3 | 272 | 11-04-2025 al 14-04-2025 | SERVICIO DE SALUD ANTOFAGASTA HOSP C CIS | CENTRAL DE COMPRAS DEL EXTRASISTEMA S.A. | Sets suministros quirúrgicos generales o accesorios | 2 | 1 | con agravantes |
| `FRAG-CB528DD20E7A` | 0,67 | 5 | 372 | 10-02-2026 al 13-02-2026 | HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR | COMERCIAL MEDTRONIC CHILE LTDA | Dispositivos endoscópicos de sutura | 2 | 2 | con agravantes |
| `FRAG-02D21C93A5D3` | 0,67 | 42 | 3.099 | 05-01-2026 al 27-03-2026 | SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | ALCON LABORATORIOS CHILE LTDA | Sets de instrumentos médicos oftalmológicos | 2 | 1 | con agravantes |
| `FRAG-508282867720` | 0,67 | 8 | 533 | 13-08-2025 al 20-08-2025 | HOSPITAL BASE OSORNO | INNOVA SOLUTIONS | Cajas o bolsas de trauma de servicios médicos de urgencia | 2 | 1 | con agravantes |
| `FRAG-2E117101CDA9` | 0,67 | 39 | 2.538 | 13-04-2026 al 24-06-2026 | UNIVERSIDAD DE CHILE | BIOMET CHILE S A | Servicios quirúrgicos | 2 | 1 | con agravantes |
| `FRAG-5D9237E8AA38` | 0,66 | 3 | 296 | 20-04-2026 al 27-04-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | LABORATORIOS ANDROMACO S.A. | Capsaicina | 2 | 1 | con agravantes |
| `FRAG-8746ACD28BE9` | 0,66 | 5 | 334 | 12-08-2025 | SERVICIO NACIONAL DE SALUD HOSPITAL CARLOS VAN BUREN | COMERCIAL MEDTRONIC CHILE LTDA | Catéteres venosos centrales | 2 | 5 | con agravantes |
| `FRAG-7B204B4CBE73` | 0,66 | 5 | 428 | 04-03-2025 | I MUNICIPALIDAD DE PUCHUNCAVI | NICOLÁS SUAZO TAPIA | Servicios de autobuses contratados | 2 | 5 | con agravantes |
| `FRAG-FB9D86466765` | 0,65 | 28 | 2.363 | 08-01-2025 al 20-02-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | JOHNSON Y JOHNSON DE CHILE S A | Sutura quirúrgica o agarradores de alambre o productos relacionados | 2 | 2 | con agravantes |
| `FRAG-05D0A670CEFE` | 0,65 | 3 | 280 | 11-02-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | DROGUERIA HOFMANN SAC | Algodoneras o fibra | 2 | 2 | con agravantes |
| `FRAG-13387EB32A3F` | 0,65 | 3 | 279 | 11-08-2025 | UNIVERSIDAD DE CHILE | LIFEMED SOLUTIONS SPA | Catéteres intravenosos periféricos para uso general | 2 | 7 | con agravantes |
| `FRAG-DFD99D39940D` | 0,65 | 3 | 271 | 29-09-2025 | HOSPITAL PADRE ALBERTO HURTADO | SOC IMPORTADORA OPTIVISION LIMITADA | Vendajes de apósitos | 2 | 4 | con agravantes |
| `FRAG-A98B15537DA5` | 0,65 | 5 | 437 | 25-02-2025 al 03-03-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | IMPORTADORA Y EXPORTADORA CAMIR SPA | Catéteres o juegos vasculares intervencional o diagnósticos | 2 | 4 | con agravantes |
| `FRAG-C442537E415A` | 0,64 | 21 | 1.422 | 13-07-2026 al 31-08-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Servicios quirúrgicos | 2 | 3 | con agravantes |
| `FRAG-3D9BC8DF5AE2` | 0,64 | 3 | 264 | 13-06-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | KARL STORZ ENDOSCOPY CHILE SPA | Resectoscopios | 2 | 2 | con agravantes |
| `FRAG-8938A38BB49B` | 0,63 | 3 | 252 | 02-02-2026 | SERVICIO DE SALUD DEL LIBERTADOR B O'HIGGINS HOSPITAL REG RANCAGUA | SUPERMERCADO SAN NICOLAS | Pan fresco | 2 | 3 | con agravantes |
| `FRAG-6E29076C9FB4` | 0,63 | 25 | 1.530 | 28-07-2026 al 17-09-2026 | UNIVERSIDAD DE CHILE | BIOMET CHILE S A | Servicios quirúrgicos | 2 | 2 | con agravantes |
| `FRAG-FE8D42EA13C6` | 0,63 | 4 | 327 | 03-09-2026 | UNIVERSIDAD DE CHILE | GE HEALTHCARE INTERNATIONAL LLC AGENCIA EN CHILE | Inyectores de agentes de contraste para los sistemas médicos de imagen o accesorios | 2 | 3 | con agravantes |
| `FRAG-AEFE69EE572F` | 0,62 | 3 | 228 | 02-09-2026 | HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR | COMERCIAL MEDTRONIC CHILE LTDA | Dispositivos endoscópicos de sutura | 2 | 3 | con agravantes |
| `FRAG-0DEF7C9EB849` | 0,61 | 152 | 10.189 | 17-01-2025 al 30-07-2025 | HOSPITAL BASE OSORNO | PINO Y CORDOVA SPA | Servicios médicos de emergencia | 2 | 2 | con agravantes |
| `FRAG-DB8B3466BC27` | 0,61 | 4 | 308 | 04-07-2025 al 10-07-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | SANOFI-AVENTIS DE CHILE S.A. | Dosificadores de medicamentos y pastillas o accesorios | 2 | 2 | con agravantes |
| `FRAG-3EA92B8C1710` | 0,61 | 19 | 1.329 | 14-01-2026 al 17-02-2026 | UNIVERSIDAD DE CHILE | AETICA SPA | Servicios quirúrgicos | 2 | 1 | con agravantes |
| `FRAG-AD877CDFB32C` | 0,72 | 7 | 600 | 27-07-2026 | UNIVERSIDAD DE CHILE | IMPORTADORA Y COMERCIALIZADORA VIKTUS SPA | Kits de circuito de ventilación | 7 | 6 | sin explicación visible |
| `FRAG-F7B737137792` | 0,64 | 6 | 464 | 25-08-2025 al 27-08-2025 | UNIVERSIDAD DE CHILE | LABORATORIOS ANDROMACO S.A. | Polisacárido de hierro | 6 | 2 | sin explicación visible |
| `FRAG-4BB9441FD6D1` | 0,94 | 5 | 497 | 13-10-2025 | Hospital Villarrica | PIMET S.A. | Agujas o sets para punción del esternón | 5 | 5 | sin explicación visible |
| `FRAG-7EECB247C6E7` | 0,94 | 5 | 486 | 24-09-2026 al 28-09-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Tijeras quirúrgicas | 5 | 1 | sin explicación visible |
| `FRAG-D6E6E3F30B01` | 0,93 | 5 | 482 | 29-05-2025 | UNIVERSIDAD DE CHILE | MORTONMED SPA | Tubos, conjuntos de tubos o acoplamientos para tubos de aparatos de anestesia con gas, o accesorios | 5 | 1 | sin explicación visible |
| `FRAG-138F4DC0651A` | 0,93 | 5 | 479 | 26-12-2025 | UNIVERSIDAD DE CHILE | POSITRONPHARMA S.A | Tecnecio Tc | 5 | 1 | sin explicación visible |
| `FRAG-9D2AF4CE18B0` | 0,68 | 6 | 463 | 23-06-2025 | UNIVERSIDAD DE CHILE | LABORATORIOS ANDROMACO S.A. | Polisacárido de hierro | 5 | 3 | sin explicación visible |
| `FRAG-896C1E2913BE` | 0,65 | 5 | 429 | 23-06-2026 | UNIVERSIDAD DE CHILE | IMPORTADORA Y COMERCIALIZADORA VIKTUS SPA | Kits de circuito de ventilación | 5 | 5 | sin explicación visible |
| `FRAG-05DFEE7BADFA` | 0,62 | 5 | 386 | 13-05-2025 | UNIVERSIDAD DE CHILE | LABORATORIOS ANDROMACO S.A. | Polisacárido de hierro | 5 | 2 | sin explicación visible |
| `FRAG-3EBEF9CA8287` | 0,97 | 7 | 673 | 23-06-2025 | Hospital Villarrica | SOC DISTRIBUIDORA COMERCIAL E INVERSIONES LAURA CARE LTDA | Botones de acceso gástrico | 4 | 4 | sin explicación visible |
| `FRAG-81C5E539E2E0` | 0,87 | 6 | 525 | 27-06-2025 | UNIVERSIDAD DE CHILE | MEDLINE CHILE SPA | Guantes quirúrgicos | 4 | 15 | sin explicación visible |
| `FRAG-F10CACA55089` | 0,87 | 4 | 399 | 27-03-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | INDUSTRIAL Y COMERCIAL BAXTER DE CHILE LTDA | Sevoflurano | 4 | 2 | sin explicación visible |
| `FRAG-7254F7F1BE73` | 0,87 | 4 | 395 | 30-04-2026 | UNIVERSIDAD DE CHILE | CSL Behring SpA | Hierro sucrosa | 4 | 3 | sin explicación visible |
| `FRAG-8C58365D0D2E` | 0,87 | 4 | 391 | 20-05-2026 | UNIVERSIDAD DE CHILE | CSL Behring SpA | Hierro sucrosa | 4 | 4 | sin explicación visible |
| `FRAG-9F617CF6C539` | 0,86 | 4 | 390 | 29-04-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Sets de nefrostomía o accesorios | 4 | 1 | sin explicación visible |
| `FRAG-E855053068D5` | 0,86 | 4 | 388 | 21-01-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Sondas o sensores de oxímetros de pulso | 4 | 1 | sin explicación visible |
| `FRAG-D08AF48EFFB7` | 0,86 | 4 | 383 | 12-11-2025 | UNIVERSIDAD DE CHILE | POSITRONPHARMA S.A | Tecnecio Tc | 4 | 1 | sin explicación visible |
| `FRAG-BC4D501461FF` | 0,86 | 4 | 383 | 28-04-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Sondas o sensores de oxímetros de pulso | 4 | 3 | sin explicación visible |
| `FRAG-B7A5CFC77451` | 0,86 | 4 | 380 | 29-07-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Grapadoras para cierre de piel | 4 | 2 | sin explicación visible |
| `FRAG-C5425039A6CE` | 0,86 | 4 | 378 | 13-05-2026 | UNIVERSIDAD DE CHILE | POSITRONPHARMA S.A | Tecnecio Tc | 4 | 2 | sin explicación visible |
| `FRAG-513EBBB8028D` | 0,86 | 4 | 376 | 24-11-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Tijeras quirúrgicas | 4 | 1 | sin explicación visible |
| `FRAG-390D2CD122DE` | 0,85 | 4 | 372 | 24-08-2026 al 25-08-2026 | UNIVERSIDAD DE CHILE | POSITRONPHARMA S.A | Tecnecio Tc | 4 | 2 | sin explicación visible |
| `FRAG-00BC75435568` | 0,85 | 4 | 371 | 10-03-2025 | UNIVERSIDAD DE CHILE | MORTONMED SPA | Tubos, conjuntos de tubos o acoplamientos para tubos de aparatos de anestesia con gas, o accesorios | 4 | 3 | sin explicación visible |
| `FRAG-276C31A0CE17` | 0,80 | 4 | 380 | 06-03-2025 al 07-03-2025 | UNIVERSIDAD DE CHILE | ADVANCED STERILIZATION PRODUCTS CHILE SpA | Antisépticos de peróxido de hidrógeno | 4 | 1 | sin explicación visible |
| `FRAG-70A139E77D6B` | 0,79 | 5 | 453 | 12-06-2025 al 18-06-2025 | UNIVERSIDAD DE CHILE | COMERCIALIZADORA DE ALIMENTOS, NUTRIENTES E INSUMO | Platos combinados frescos | 4 | 1 | sin explicación visible |
| `FRAG-5A35CDCD7B01` | 0,72 | 7 | 515 | 19-06-2026 al 25-06-2026 | UNIVERSIDAD DE CHILE | Gabriel | Equipo de difracción de rayos X | 4 | 4 | sin explicación visible |
| `FRAG-68EA2812BF26` | 0,71 | 4 | 338 | 06-08-2025 | UNIVERSIDAD DE CHILE | SCHONFELDT VIDAMEDICA SPA | Jeringas médicas con aguja | 4 | 16 | sin explicación visible |
| `FRAG-3706312DB239` | 0,69 | 6 | 479 | 31-07-2025 | Hospital Villarrica | TECNIKA S A | Mascarillas o correas de presión positiva continua en la vía aérea (CPAP) | 4 | 6 | sin explicación visible |
| `FRAG-848B0AB51835` | 0,68 | 6 | 458 | 06-05-2025 al 07-05-2025 | UNIVERSIDAD DE CHILE | MEDLINE CHILE SPA | Guantes quirúrgicos | 4 | 17 | sin explicación visible |
| `FRAG-E9486182ADC7` | 0,66 | 9 | 585 | 29-08-2025 al 01-09-2025 | SERVICIO DE SALUD SUR HOSPITAL SANATORIO EL PINO | SUR MEDICAL SPA | Agujas de punción, revestimientos, obturadores o cánulas para endoscopia, o bandejas de procedimiento, kits o productos relacionados | 4 | 7 | sin explicación visible |
| `FRAG-5196D47AEB55` | 0,63 | 6 | 350 | 17-10-2025 al 22-10-2025 | UNIVERSIDAD DE CHILE | DISTRIBUIDORA ROYAL CHILE SPA | Jeringas para extracción de sangre | 4 | 3 | sin explicación visible |
| `FRAG-D1DF2F7C8FB3` | 0,88 | 5 | 490 | 17-06-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Kit de grapadora | 3 | 1 | sin explicación visible |
| `FRAG-A9F346E588E7` | 0,87 | 4 | 400 | 29-01-2025 | SERVICIO DE SALUD SUR HOSPITAL SANATORIO EL PINO | HOSPITALIA PRODUCTOS MEDICOS LTDA | Guantes quirúrgicos | 3 | 12 | sin explicación visible |
| `FRAG-C9E92D558E25` | 0,83 | 6 | 549 | 23-06-2025 | UNIVERSIDAD DE CHILE | HOSPIRA CHILE LIMITADA | Sondas quirúrgicas | 3 | 1 | sin explicación visible |
| `FRAG-D4D4885F0838` | 0,80 | 6 | 495 | 19-08-2025 al 27-08-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Pinzas quirúrgicas | 3 | 1 | sin explicación visible |
| `FRAG-22738047842E` | 0,80 | 3 | 300 | 18-05-2026 | UNIVERSIDAD DE CHILE | PRODUCTOS MEDICOS PROMEDON CHILE S A | Posicionadores quirúrgicos de implante | 3 | 2 | sin explicación visible |
| `FRAG-10CF8D501226` | 0,80 | 3 | 299 | 21-04-2026 | UNIVERSIDAD DE CHILE | NOVOFARMA SERVICE S A | Fibrinogeno | 3 | 1 | sin explicación visible |
| `FRAG-274439EBB170` | 0,80 | 3 | 297 | 24-11-2025 | UNIVERSIDAD DE CHILE | LABORATORIOS ANDROMACO S.A. | Hierro sucrosa | 3 | 1 | sin explicación visible |
| `FRAG-8FF95A9161E0` | 0,79 | 3 | 296 | 13-03-2026 | UNIVERSIDAD DE CHILE | LABORATORIOS ANDROMACO S.A. | Hierro sucrosa | 3 | 3 | sin explicación visible |
| `FRAG-E82E7F65B9B7` | 0,79 | 3 | 296 | 13-03-2026 | UNIVERSIDAD DE CHILE | LABORATORIOS ANDROMACO S.A. | Polisacárido de hierro | 3 | 2 | sin explicación visible |
| `FRAG-5397B07789A8` | 0,79 | 3 | 296 | 07-09-2026 | UNIVERSIDAD DE CHILE | CSL Behring SpA | Hierro sucrosa | 3 | 1 | sin explicación visible |
| `FRAG-6471FF28C564` | 0,79 | 3 | 295 | 09-04-2025 | UNIVERSIDAD DE CHILE | Dispositivos Médicos S.p.A | Kits de accesorios de monitorización de electrocardiografía (ECG) | 3 | 3 | sin explicación visible |
| `FRAG-342E72B2F283` | 0,79 | 3 | 293 | 24-03-2025 | UNIVERSIDAD DE CHILE | Mediland Spa | Trocares quirúrgicos para uso general o accesorios | 3 | 3 | sin explicación visible |
| `FRAG-A767D959A075` | 0,79 | 3 | 289 | 30-03-2026 | UNIVERSIDAD DE CHILE | DISTRIBUIDORA ROYAL CHILE SPA | Jeringas para extracción de sangre | 3 | 2 | sin explicación visible |
| `FRAG-BA321D39705D` | 0,79 | 3 | 289 | 12-08-2025 | UNIVERSIDAD DE CHILE | GLOBAL HEALTHCARE CHILE L P OFICINA DE REPRESENTACION EN CHILE | Contenedores de recogida de orina | 3 | 3 | sin explicación visible |
| `FRAG-407031915DC0` | 0,79 | 3 | 284 | 09-06-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Posicionadores quirúrgicos de implante | 3 | 1 | sin explicación visible |
| `FRAG-1CD424438AA2` | 0,79 | 3 | 283 | 23-09-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Sondas o sensores de oxímetros de pulso | 3 | 5 | sin explicación visible |
| `FRAG-CF9C902B7C92` | 0,79 | 3 | 282 | 11-04-2025 | UNIVERSIDAD DE CHILE | COMPAÑIA COMERCIALIZADORA DE ARTICULOS MEDICOS | Sostenes o aparatos vasculares o de compresión | 3 | 3 | sin explicación visible |
| `FRAG-4AD4D4B025A8` | 0,79 | 3 | 282 | 16-01-2025 | UNIVERSIDAD DE CHILE | Dispositivos Médicos S.p.A | Kits de accesorios de monitorización de electrocardiografía (ECG) | 3 | 3 | sin explicación visible |
| `FRAG-E23DF848BAD2` | 0,78 | 3 | 280 | 10-06-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Disectores quirúrgicos | 3 | 1 | sin explicación visible |
| `FRAG-F03A30FC2383` | 0,73 | 9 | 560 | 09-04-2026 al 16-04-2026 | UNIVERSIDAD DE CHILE | BOSTON SCIENTIFIC CHILE SPA | Servicios quirúrgicos | 3 | 2 | sin explicación visible |
| `FRAG-35D2B856BF45` | 0,71 | 3 | 294 | 27-08-2025 al 03-09-2025 | UNIVERSIDAD DE CHILE | LABORATORIOS ANDROMACO S.A. | Lidocaína | 3 | 2 | sin explicación visible |
| `FRAG-12B5AC7F53C0` | 0,71 | 3 | 286 | 18-03-2026 al 23-03-2026 | UNIVERSIDAD DE CHILE | POSITRONPHARMA S.A | Tecnecio Tc | 3 | 2 | sin explicación visible |
| `FRAG-11BD4940652A` | 0,69 | 12 | 496 | 10-02-2025 | UNIVERSIDAD DE CHILE | COMERCIALIZADORA TERUMO CHILE LIMITADA | Servicios quirúrgicos | 3 | 3 | sin explicación visible |
| `FRAG-CB293290FD92` | 0,66 | 5 | 447 | 26-05-2026 al 03-06-2026 | UNIVERSIDAD DE CHILE | B BRAUN MEDICAL SPA | Filtros transductores de la unidad de hemodiálisis | 3 | 3 | sin explicación visible |
| `FRAG-CB2E92FEF746` | 0,63 | 8 | 604 | 23-09-2026 | UNIVERSIDAD DE CHILE | VANTIVE LABORATORIOS LIMITADA | Soluciones de diálisis peritoneal | 3 | 1 | sin explicación visible |
| `FRAG-602AF21E208D` | 0,63 | 5 | 416 | 30-03-2026 | UNIVERSIDAD DE CHILE | MEDIPLEX S A | Kits de circuito de ventilación | 3 | 5 | sin explicación visible |
| `FRAG-1123A8C9D156` | 0,85 | 4 | 373 | 30-04-2026 al 07-05-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Electrodos neonatales de cinta o anillo de electrocardiografía (ECG) | 2 | 5 | sin explicación visible |
| `FRAG-AA4F370B1079` | 0,81 | 5 | 419 | 07-07-2026 al 10-07-2026 | UNIVERSIDAD DE CHILE | POSITRONPHARMA S.A | Tecnecio Tc | 2 | 2 | sin explicación visible |
| `FRAG-8546DF2A3ABE` | 0,80 | 3 | 299 | 17-10-2025 | Hospital Villarrica | INNOVA MEDICAL | Electrodos o sondas de litotripia | 2 | 4 | sin explicación visible |
| `FRAG-61F56C4D0928` | 0,78 | 11 | 765 | 02-07-2026 al 15-07-2026 | UNIVERSIDAD DE CHILE | BIOMET CHILE S A | Servicios quirúrgicos | 2 | 2 | sin explicación visible |
| `FRAG-11D4C176A625` | 0,74 | 3 | 292 | 09-04-2025 | UNIVERSIDAD DE CHILE | HOSPIRA CHILE LIMITADA | Sondas quirúrgicas | 2 | 1 | sin explicación visible |
| `FRAG-EC1EE3197337` | 0,74 | 11 | 749 | 26-09-2025 al 03-10-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Servicios quirúrgicos | 2 | 2 | sin explicación visible |
| `FRAG-50FF60A60FB5` | 0,74 | 4 | 386 | 28-08-2025 al 01-09-2025 | UNIVERSIDAD DE CHILE | HOSPIRA CHILE LIMITADA | Sondas quirúrgicas | 2 | 1 | sin explicación visible |
| `FRAG-DD0C65FAFC78` | 0,73 | 4 | 370 | 18-03-2025 al 24-03-2025 | UNIVERSIDAD DE CHILE | HOSPIRA CHILE LIMITADA | Sondas quirúrgicas | 2 | 3 | sin explicación visible |
| `FRAG-1E9C2B0B7F77` | 0,72 | 4 | 365 | 29-07-2026 | SERVICIO DE SALUD ARAUCANIA NORTE HOSPITAL DE ANGOL | ALATHEIA MEDICAL SPA | Vectores o kits de clonación de reacción en cadena de la polimerasa (PCR) | 2 | 1 | sin explicación visible |
| `FRAG-FBC3064EC930` | 0,72 | 2 | 200 | 22-06-2026 | UNIVERSIDAD DE CHILE | Sylex Biomédica Spa | Equipo de análisis de inyección de fluidos | 2 | 10 | sin explicación visible |
| `FRAG-99311F64AF12` | 0,72 | 2 | 199 | 22-09-2026 | UNIVERSIDAD DE CHILE | PRODUCTOS MEDICOS PROMEDON CHILE S A | Posicionadores quirúrgicos de implante | 2 | 3 | sin explicación visible |
| `FRAG-23128992B0B5` | 0,72 | 2 | 199 | 23-06-2025 | UNIVERSIDAD DE CHILE | INMOBILIARIA EL CERRO SPA | Vendas de gasa | 2 | 4 | sin explicación visible |
| `FRAG-30B13A945F01` | 0,72 | 2 | 199 | 10-07-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Electrodos neonatales de cinta o anillo de electrocardiografía (ECG) | 2 | 2 | sin explicación visible |
| `FRAG-874E2A55059F` | 0,72 | 2 | 199 | 27-07-2026 | UNIVERSIDAD DE CHILE | MARCO ANTONIO | Kits de circuito de ventilación | 2 | 2 | sin explicación visible |
| `FRAG-C4D0E9416819` | 0,72 | 2 | 199 | 19-08-2026 | UNIVERSIDAD DE CHILE | DISTRIBUIDORA ROYAL CHILE SPA | Jeringas para extracción de sangre | 2 | 5 | sin explicación visible |
| `FRAG-0EF3CF476A04` | 0,72 | 2 | 199 | 23-07-2026 | UNIVERSIDAD DE CHILE | Dispositivos Médicos S.p.A | Transductores ecográficos médicos de ultrasonidos, efecto Doppler o eco, o accesorios | 2 | 4 | sin explicación visible |
| `FRAG-564CC95A975D` | 0,72 | 2 | 199 | 09-07-2026 | UNIVERSIDAD DE CHILE | Dispositivos Médicos S.p.A | Transductores ecográficos médicos de ultrasonidos, efecto Doppler o eco, o accesorios | 2 | 3 | sin explicación visible |
| `FRAG-741BA05EE713` | 0,72 | 2 | 199 | 30-07-2026 | UNIVERSIDAD DE CHILE | HEMISFERIO SUR S.A. | Transductores ecográficos médicos de ultrasonidos, efecto Doppler o eco, o accesorios | 2 | 5 | sin explicación visible |
| `FRAG-7EB5B63C9857` | 0,72 | 2 | 199 | 26-08-2026 | UNIVERSIDAD DE CHILE | Dispositivos Médicos S.p.A | Transductores ecográficos médicos de ultrasonidos, efecto Doppler o eco, o accesorios | 2 | 3 | sin explicación visible |
| `FRAG-2D10CFEED4FA` | 0,72 | 2 | 198 | 16-12-2025 | UNIVERSIDAD DE CHILE | LABORATORIOS ANDROMACO S.A. | Carbonilo de hierro | 2 | 4 | sin explicación visible |
| `FRAG-43A7B361D169` | 0,72 | 2 | 198 | 20-01-2026 | UNIVERSIDAD DE CHILE | LABORATORIOS ANDROMACO S.A. | Polisacárido de hierro | 2 | 3 | sin explicación visible |
| `FRAG-C2131634B8E0` | 0,72 | 2 | 197 | 21-01-2025 | UNIVERSIDAD DE CHILE | COMERCIAL LBF LIMITADA | Coberturas para apósitos | 2 | 4 | sin explicación visible |
| `FRAG-AE1A0FCC8687` | 0,72 | 2 | 197 | 12-08-2026 | UNIVERSIDAD DE CHILE | CSL Behring SpA | Globulinas o factores antihemofílicos | 2 | 1 | sin explicación visible |
| `FRAG-F8D3CCE7615A` | 0,72 | 2 | 197 | 27-05-2026 | UNIVERSIDAD DE CHILE | NOVOFARMA SERVICE S A | Fibrinogeno | 2 | 1 | sin explicación visible |
| `FRAG-73C4F477309A` | 0,72 | 2 | 197 | 19-06-2026 | UNIVERSIDAD DE CHILE | Dispositivos Médicos S.p.A | Sets de extensión para catéteres intravenosos o arteriales | 2 | 5 | sin explicación visible |
| `FRAG-3718E9AA2D0A` | 0,72 | 2 | 196 | 30-07-2026 | UNIVERSIDAD DE CHILE | Dispositivos Médicos S.p.A | Sets de extensión para catéteres intravenosos o arteriales | 2 | 8 | sin explicación visible |
| `FRAG-3CCD09AE75ED` | 0,72 | 2 | 196 | 17-02-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | ALCON LABORATORIOS CHILE LTDA | Lentes de pruebas de visión oftalmológicas o accesorios | 2 | 2 | sin explicación visible |
| `FRAG-DDB4F28934B0` | 0,72 | 2 | 196 | 01-10-2025 | ILUSTRE MUNICIPALIDAD DE PUTRE | ZENÓN VÍCTOR CALLE POMA | Arriendo de viviendas | 2 | 3 | sin explicación visible |
| `FRAG-F1124721F2D6` | 0,72 | 2 | 196 | 29-04-2025 | SERVICIO DE SALUD DEL MAULE HOSPITAL DE CURICO | ABBOTT LABORATORIES DE CHILE LTDA | Sopladores accesorios quirúrgicos de la arteria coronaria | 2 | 2 | sin explicación visible |
| `FRAG-7FD7E92B2951` | 0,72 | 2 | 196 | 31-03-2025 | UNIVERSIDAD DE CHILE | PARACARE S.P.A. | Colchones o accesorios de cuidado del paciente | 2 | 11 | sin explicación visible |
| `FRAG-793EB492ABF3` | 0,72 | 2 | 196 | 11-08-2025 | UNIVERSIDAD DE CHILE | Dispositivos Médicos S.p.A | Kits de accesorios de monitorización de electrocardiografía (ECG) | 2 | 1 | sin explicación visible |
| `FRAG-D6C3729770CE` | 0,72 | 2 | 196 | 27-05-2025 | UNIVERSIDAD DE CHILE | Dispositivos Médicos S.p.A | Kits de accesorios de monitorización de electrocardiografía (ECG) | 2 | 3 | sin explicación visible |
| `FRAG-C7F99237FC3F` | 0,72 | 2 | 195 | 14-10-2025 | HOSPITAL BASE OSORNO | UNIVERSIDAD AUSTRAL DE CHILE | Sistemas estereotacticás de biopsia | 2 | 1 | sin explicación visible |
| `FRAG-B7A2A0CA9DFE` | 0,72 | 2 | 195 | 09-12-2025 | SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | SUR MEDICAL SPA | Dispositivos de medición del espesor | 2 | 4 | sin explicación visible |
| `FRAG-88BFA38D477E` | 0,72 | 2 | 194 | 21-04-2025 | UNIVERSIDAD DE CHILE | Mediland Spa | Trocares quirúrgicos para uso general o accesorios | 2 | 3 | sin explicación visible |
| `FRAG-0801BA577BFF` | 0,72 | 2 | 194 | 24-03-2025 | UNIVERSIDAD DE CHILE | COMPAÑIA COMERCIALIZADORA DE ARTICULOS MEDICOS | Sostenes o aparatos vasculares o de compresión | 2 | 4 | sin explicación visible |
| `FRAG-741E3978C7CB` | 0,72 | 2 | 194 | 13-05-2025 | UNIVERSIDAD DE CHILE | JUAN BASTIÁN GUERRERO VILLAGRA | Mascarillas de aislamiento o quirófano para el personal sanitario | 2 | 7 | sin explicación visible |
| `FRAG-85A50D8888C1` | 0,72 | 2 | 194 | 04-12-2025 | SERVICIO NACIONAL DE SALUD HOSPITAL DE PUERTO AYSEN | SOCIEDAD OFTALMOLOGICA CONTRERAS SPA | Servicios de consulta médica | 2 | 2 | sin explicación visible |
| `FRAG-07E99D5C1622` | 0,72 | 2 | 194 | 09-05-2025 | UNIVERSIDAD DE CHILE | COMERCIAL LBF LIMITADA | Apósitos secos | 2 | 7 | sin explicación visible |
| `FRAG-39E0A93E2D1C` | 0,72 | 2 | 194 | 23-04-2025 | UNIVERSIDAD DE CHILE | MORTONMED SPA | Tubos, conjuntos de tubos o acoplamientos para tubos de aparatos de anestesia con gas, o accesorios | 2 | 5 | sin explicación visible |
| `FRAG-69BB2F7D3C11` | 0,72 | 2 | 194 | 06-08-2025 | UNIVERSIDAD DE CHILE | IMPORTADORA Y COMERCIALIZADORA VIKTUS SPA | Tubos, conjuntos de tubos o acoplamientos para tubos de aparatos de anestesia con gas, o accesorios | 2 | 6 | sin explicación visible |
| `FRAG-F3667BD32394` | 0,72 | 2 | 194 | 24-08-2025 | UNIVERSIDAD DE CHILE | IMPORTADORA Y COMERCIALIZADORA VIKTUS SPA | Tubos, conjuntos de tubos o acoplamientos para tubos de aparatos de anestesia con gas, o accesorios | 2 | 7 | sin explicación visible |
| `FRAG-4F2CE6F360D0` | 0,72 | 2 | 194 | 19-06-2025 | SERVICIO DE SALUD ANTOFAGASTA HOSP C CIS | PRODUCTOS MEDICOS PROMEDON CHILE S A | Kit de preparación para prótesis de pene | 2 | 3 | sin explicación visible |
| `FRAG-2991AA716FA9` | 0,72 | 2 | 194 | 13-04-2026 | SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | SUR MEDICAL SPA | Cámaras de video endoscópicas o grabadoras, adaptadores o accesorios | 2 | 2 | sin explicación visible |
| `FRAG-4D9D42132E75` | 0,72 | 2 | 194 | 15-01-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | LABORATORIOS ANDROMACO S.A. | Vacuna BCG | 2 | 1 | sin explicación visible |
| `FRAG-6EDF5C4F8C8E` | 0,72 | 2 | 193 | 16-04-2025 | UNIVERSIDAD DE CHILE | GLOBAL HEALTHCARE CHILE L P OFICINA DE REPRESENTACION EN CHILE | Sistemas de recolección de las venas | 2 | 3 | sin explicación visible |
| `FRAG-40943AAF5A12` | 0,72 | 2 | 193 | 21-07-2025 | UNIVERSIDAD DE CHILE | IMPORTADORA P&E SOLUCIONES INDUSTRIALES SPA | Controles de esterilización | 2 | 2 | sin explicación visible |
| `FRAG-EDA666A8DCE5` | 0,72 | 2 | 193 | 30-03-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Pinzas quirúrgicas | 2 | 2 | sin explicación visible |
| `FRAG-BC8DE71AFF4D` | 0,72 | 2 | 192 | 06-10-2025 | UNIVERSIDAD DE CHILE | MORTONMED SPA | Tubos, conjuntos de tubos o acoplamientos para tubos de aparatos de anestesia con gas, o accesorios | 2 | 5 | sin explicación visible |
| `FRAG-BBF94BCCF6C2` | 0,72 | 2 | 192 | 30-07-2025 | UNIVERSIDAD DE CHILE | COMPAÑIA COMERCIALIZADORA DE ARTICULOS MEDICOS | Sostenes o aparatos vasculares o de compresión | 2 | 5 | sin explicación visible |
| `FRAG-73D10CB040C1` | 0,72 | 2 | 191 | 03-02-2025 | SERVICIO DE SALUD VALDIVIA HOSPITAL BASE | TECNOIMAGEN S A | Agujas mamarias de localización | 2 | 1 | sin explicación visible |
| `FRAG-8F68716E26E7` | 0,72 | 2 | 191 | 07-08-2025 | HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR | VANTIVE LABORATORIOS LIMITADA | Conexiones de tubo | 2 | 1 | sin explicación visible |
| `FRAG-2307950E268D` | 0,72 | 2 | 189 | 25-08-2026 | COMPLEJO ASISTENCIAL DR. SOTERO DEL RIO | CENTRAL DE COMPRAS DEL EXTRASISTEMA S.A. | Tubos o estiradores endoscópicos | 2 | 4 | sin explicación visible |
| `FRAG-93A02954B403` | 0,72 | 7 | 602 | 22-07-2026 al 05-08-2026 | UNIVERSIDAD DE CHILE | AETICA SPA | Servicios quirúrgicos | 2 | 1 | sin explicación visible |
| `FRAG-8DB7922BFFC3` | 0,72 | 2 | 188 | 15-04-2025 | UNIVERSIDAD DE CHILE | GLOBAL HEALTHCARE CHILE L P OFICINA DE REPRESENTACION EN CHILE | Packs quirúrgicos | 2 | 1 | sin explicación visible |
| `FRAG-05A6DE9B11C9` | 0,72 | 2 | 188 | 25-07-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Sensores o reguladores de caudal, o componentes | 2 | 2 | sin explicación visible |
| `FRAG-614AC4CA7A60` | 0,72 | 2 | 188 | 23-06-2026 | UNIVERSIDAD DE CHILE | GUERBET CHILE LTDA.( EX MALLICKRODT CHILE LTDA) | Equipo de examen por rayos X | 2 | 2 | sin explicación visible |
| `FRAG-7D8B57C23EB2` | 0,72 | 2 | 187 | 13-07-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Guías o calibres de intubación | 2 | 3 | sin explicación visible |
| `FRAG-39E8898CE979` | 0,72 | 2 | 187 | 26-08-2025 | UNIVERSIDAD DE CHILE | COMPAÑIA COMERCIALIZADORA DE ARTICULOS MEDICOS | Sostenes o aparatos vasculares o de compresión | 2 | 3 | sin explicación visible |
| `FRAG-A1B30EFF11D0` | 0,72 | 2 | 187 | 08-08-2025 | UNIVERSIDAD DE CHILE | i-SENS Chile SPA | Cintas indicadores de esterilización | 2 | 4 | sin explicación visible |
| `FRAG-24C7A05A63AE` | 0,72 | 2 | 187 | 30-04-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Tijeras quirúrgicas | 2 | 1 | sin explicación visible |
| `FRAG-D19DA3936AE0` | 0,72 | 2 | 187 | 19-05-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | Dispositivos Médicos S.p.A | Catéteres de línea arterial | 2 | 13 | sin explicación visible |
| `FRAG-8523A21ECA68` | 0,72 | 2 | 187 | 09-06-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Guías o calibres de intubación | 2 | 1 | sin explicación visible |
| `FRAG-4DE3753A62A8` | 0,71 | 2 | 186 | 07-09-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MIDACOR LIMITADA | Retractores quirúrgicos de fibra óptica iluminados | 2 | 1 | sin explicación visible |
| `FRAG-6FE5F10AD3F4` | 0,71 | 2 | 186 | 28-07-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Sets de nefrostomía o accesorios | 2 | 2 | sin explicación visible |
| `FRAG-34B32B2AD356` | 0,71 | 2 | 186 | 05-11-2025 | UNIVERSIDAD DE CHILE | Comercializadora Aleffarma Ltda | Verde indocianina | 2 | 3 | sin explicación visible |
| `FRAG-2B8A27FB86A4` | 0,71 | 2 | 185 | 10-04-2026 | SERVICIO NACIONAL DE SALUD HOSPITAL CARLOS VAN BUREN | B BRAUN MEDICAL SPA | Soluciones ‘dialsate’ de hemodiálisis | 2 | 2 | sin explicación visible |
| `FRAG-7B4A598D2675` | 0,71 | 2 | 185 | 18-03-2025 | UNIVERSIDAD DE CHILE | GADOR LIMITADA | Melfalan | 2 | 1 | sin explicación visible |
| `FRAG-95C5B4076115` | 0,71 | 2 | 185 | 24-03-2025 | UNIVERSIDAD DE CHILE | HOSPITALIA PRODUCTOS MEDICOS LTDA | Contenedores de recogida de orina | 2 | 7 | sin explicación visible |
| `FRAG-DA6064CE77D8` | 0,71 | 2 | 184 | 17-02-2026 | SERVICIO DE SALUD ANTOFAGASTA HOSP C CIS | COMERCIALIZADORA WILLIAM VILLALOBOS ABARCA SPA | Estiletes de intubación | 2 | 4 | sin explicación visible |
| `FRAG-81C8805F1B89` | 0,71 | 2 | 184 | 02-04-2025 | UNIVERSIDAD DE CHILE | RAB MEDICAL SOLUTIONS SPA | Vendajes de apósitos | 2 | 4 | sin explicación visible |
| `FRAG-725053029689` | 0,71 | 2 | 183 | 11-09-2026 | UNIVERSIDAD DE CHILE | IMEDICA DEL PACIFICO LTDA. | Kits de circuito de ventilación | 2 | 3 | sin explicación visible |
| `FRAG-750E0D924E84` | 0,71 | 2 | 183 | 12-08-2025 | UNIVERSIDAD DE CHILE | HOSPITALIA PRODUCTOS MEDICOS LTDA | Contenedores de recogida de orina | 2 | 8 | sin explicación visible |
| `FRAG-68100C8C7922` | 0,71 | 2 | 183 | 28-07-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Tijeras quirúrgicas | 2 | 1 | sin explicación visible |
| `FRAG-49CD40AF2B54` | 0,71 | 2 | 182 | 01-09-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Tijeras quirúrgicas | 2 | 2 | sin explicación visible |
| `FRAG-7AD2943F96E1` | 0,71 | 2 | 181 | 19-08-2026 | UNIVERSIDAD DE CHILE | DOGGU SPA | Tubos, conjuntos de tubos o acoplamientos para tubos de aparatos de anestesia con gas, o accesorios | 2 | 9 | sin explicación visible |
| `FRAG-A7EE137ED551` | 0,71 | 2 | 181 | 03-09-2026 | UNIVERSIDAD DE CHILE | GUERBET CHILE LTDA.( EX MALLICKRODT CHILE LTDA) | Equipo de examen por rayos X | 2 | 3 | sin explicación visible |
| `FRAG-8DB4D0EA37E2` | 0,70 | 10 | 665 | 29-01-2025 al 03-02-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Grapadoras para cierre de piel | 2 | 1 | sin explicación visible |
| `FRAG-85B9406B1C4C` | 0,68 | 7 | 365 | 03-06-2025 al 09-06-2025 | Hospital Villarrica | PRODUCTOS MEDICOS PROMEDON CHILE S A | Sets de drenaje biliar por endoscopia | 2 | 2 | sin explicación visible |
| `FRAG-7B5B8455A9C0` | 0,67 | 13 | 848 | 28-07-2025 al 07-08-2025 | UNIVERSIDAD DE CHILE | COMERCIALIZADORA TERUMO CHILE LIMITADA | Servicios quirúrgicos | 2 | 1 | sin explicación visible |
| `FRAG-C19AE68662AE` | 0,66 | 3 | 286 | 13-10-2025 al 17-10-2025 | Hospital Villarrica | Global Clinic | Pantallas protectoras para el oído | 2 | 2 | sin explicación visible |
| `FRAG-A320B81F82A9` | 0,65 | 3 | 282 | 19-08-2025 al 22-08-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | BIOMUNDO | Sets de suministro de contrastes para angiografía | 2 | 2 | sin explicación visible |
| `FRAG-3084E41BCAAB` | 0,65 | 5 | 409 | 23-06-2026 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Grapadoras para cierre de piel | 2 | 2 | sin explicación visible |
| `FRAG-190E3CF59663` | 0,65 | 5 | 406 | 12-11-2025 | UNIVERSIDAD DE CHILE | IMPORTADORA Y EXPORTADORA CAMIR SPA | Servicios quirúrgicos | 2 | 1 | sin explicación visible |
| `FRAG-3F696F39BBDB` | 0,65 | 12 | 921 | 13-05-2026 al 18-05-2026 | UNIVERSIDAD DE CHILE | CMS Medical Chile | Servicios quirúrgicos | 2 | 2 | sin explicación visible |
| `FRAG-7FED17302287` | 0,65 | 11 | 728 | 10-02-2025 al 13-02-2025 | UNIVERSIDAD DE CHILE | CMS Medical Chile | Servicios quirúrgicos | 2 | 1 | sin explicación visible |
| `FRAG-19D242CA7F21` | 0,64 | 9 | 494 | 26-01-2026 al 11-02-2026 | UNIVERSIDAD DE CHILE | BIOMET CHILE S A | Servicios quirúrgicos | 2 | 1 | sin explicación visible |
| `FRAG-C64DCA2A7ADD` | 0,62 | 12 | 914 | 21-07-2025 al 22-07-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Servicios quirúrgicos | 2 | 1 | sin explicación visible |
| `FRAG-2917B700470C` | 0,62 | 3 | 226 | 02-04-2026 | UNIVERSIDAD DE CHILE | GLAXOSMITHKLINE CHILE FARMACEUTICA LIMITADA | Vacuna antihepatitis B | 2 | 3 | sin explicación visible |
| `FRAG-D24CC85A3545` | 0,62 | 9 | 557 | 25-07-2025 al 01-08-2025 | UNIVERSIDAD DE CHILE | CMS Medical Chile | Servicios quirúrgicos | 2 | 2 | sin explicación visible |
| `FRAG-31BAFB62A6EC` | 0,62 | 4 | 393 | 20-04-2026 al 04-05-2026 | SERVICIO DE SALUD METROPOLITANA NORTE HOSPITAL SAN JOSE | INTERCONTINENTAL GROUP SPA | Anfotericina B | 2 | 12 | sin explicación visible |
| `FRAG-5D2DB0DC195E` | 0,62 | 8 | 520 | 21-11-2025 | UNIVERSIDAD DE CHILE | VANTIVE LABORATORIOS LIMITADA | Soluciones de diálisis peritoneal | 2 | 1 | sin explicación visible |
| `FRAG-95A07210BC8E` | 0,61 | 11 | 662 | 17-11-2025 al 11-12-2025 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Servicios quirúrgicos | 2 | 3 | sin explicación visible |
| `FRAG-10D449C22240` | 0,60 | 3 | 204 | 25-08-2026 | UNIVERSIDAD DE CHILE | B BRAUN MEDICAL SPA | Servicios quirúrgicos | 2 | 2 | sin explicación visible |
| `FRAG-21C501CB67AE` | 0,82 | 9 | 767 | 04-03-2025 al 07-03-2025 | UNIVERSIDAD DE CHILE | COMERCIALIZADORA TERUMO CHILE LIMITADA | Servicios quirúrgicos | 5 | 2 | explicación visible |
| `FRAG-5329650E26FF` | 0,81 | 5 | 405 | 18-01-2025 al 21-01-2025 | HOSPITAL DOCTOR HERNAN HENRIQUEZ ARAVENA | Rodrigo Hernán | Habitación sencilla | 4 | 5 | explicación visible |
| `FRAG-1839AC614AEF` | 0,71 | 114 | 7.614 | 30-05-2025 al 22-10-2025 | HOSPITAL BASE OSORNO | JOHNSON Y JOHNSON DE CHILE S A | Cajas o bolsas de trauma de servicios médicos de urgencia | 3 | 2 | explicación visible |
| `FRAG-FB92170D2496` | 0,62 | 11 | 585 | 28-10-2025 al 30-10-2025 | UNIVERSIDAD DE CHILE | VANTIVE LABORATORIOS LIMITADA | Unidades de diálisis peritoneal | 3 | 3 | explicación visible |
| `FRAG-85E9939A799B` | 0,72 | 2 | 200 | 28-08-2026 | UNIVERSIDAD DE CHILE | CARDIOTEC VASCULAR LIMITADA | Solución de cloruro sódico para irrigación | 2 | 2 | explicación visible |
| `FRAG-BCE9F0BA281B` | 0,68 | 7 | 521 | 24-07-2025 | UNIVERSIDAD DE CHILE | VANTIVE LABORATORIOS LIMITADA | Unidades de diálisis peritoneal | 2 | 1 | explicación visible |

## 7. Casos de un solo oferente con presupuesto en el tope

Los 35 casos que cumplen la segunda lectura y no están en la lista anterior: todas sus cotizaciones se consultaron, en todas cotizó un solo proveedor y cada presupuesto fue de 90 UTM o más. La última columna es la parte de las otras cotizaciones consultadas del organismo que tuvo un solo oferente, y sobre cuántas se calculó.

| Caso | Score | Órdenes | Suma (UTM) | Fechas | Organismo | Proveedor | Producto principal | Un oferente en el organismo |
|---|---|---|---|---|---|---|---|---|
| `FRAG-20DB271538F7` | 0,97 | 7 | 700 | 20-02-2025 | SERVICIO NACIONAL DE SALUD HOSPITAL DE LEBU | S.G.C DIESEL LTDA | Vehículos de servicio | sin referencia |
| `FRAG-E5AD14F392BA` | 0,90 | 7 | 641 | 24-02-2025 al 07-03-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | B BRAUN MEDICAL SPA | Bombas para infusión de heparina de la unidad de hemodiálisis | 42 % de 563 |
| `FRAG-BB9F3B8CE659` | 0,88 | 13 | 1.231 | 30-04-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | FRIMED SPA | Catéteres intravenosos periféricos para uso general | 41 % de 557 |
| `FRAG-BCF3532CFDA1` | 0,87 | 4 | 400 | 31-03-2025 | SERVICIO NACIONAL ARAUCANIA SUR HOSPITAL DR ABRAHAM GODOY PENA LAUTARO | PACIFIC MEDICAL SOLUTIONS SPA | Servicios de consulta médica | sin referencia |
| `FRAG-491D7204E348` | 0,79 | 3 | 296 | 05-03-2026 | UNIVERSIDAD DE CHILE | ALEJANDRO NICOLÁS PINTO REZZIO | Prensas de laboratorio | 60 % de 1.918 |
| `FRAG-AB133E07019A` | 0,76 | 4 | 381 | 16-05-2025 al 19-05-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | ALCON LABORATORIOS CHILE LTDA | Accesorios oftalmológicos para retinoscopia | 42 % de 566 |
| `FRAG-1FB40E52129C` | 0,73 | 13 | 1.176 | 23-07-2025 | HOSPITAL PADRE ALBERTO HURTADO | SOCIEDAD COMERCIALIZADORA DE INSUMOS MEDICOS CLP S.A. | Dispositivos de sujeción protésica o accesorios | sin referencia |
| `FRAG-1F3D4EA2C4F3` | 0,72 | 2 | 200 | 19-08-2026 | UNIVERSIDAD DE CHILE | MAXICARE SPA | Servicios de ambulancia | 60 % de 1.919 |
| `FRAG-5702824BC593` | 0,72 | 2 | 200 | 17-01-2025 | SERV NAC SALUD HOSPITAL DE LOS ANDES | Aguirre, Bravo y Mellado Limitada | Transductores ecográficos médicos de ultrasonidos, efecto Doppler o eco, o accesorios | sin referencia |
| `FRAG-ED5522BC7608` | 0,72 | 2 | 200 | 19-02-2026 | I MUNICIPALIDAD DE ANTOFAGASTA | SERVICIOS KAUKARI SPA | Mejora de pastos | sin referencia |
| `FRAG-D033B88AB707` | 0,72 | 2 | 199 | 30-06-2025 | CORPORACION DE DESARROLLO SOCIAL DE BUIN | UD PUBLISHING CHILE SPA | Libros de evaluación | 51 % de 491 |
| `FRAG-A892566D0767` | 0,72 | 2 | 199 | 29-12-2025 | SERVICIO DE SALUD SUR HOSPITAL SANATORIO EL PINO | B BRAUN MEDICAL SPA | Soluciones ‘dialsate’ de hemodiálisis | 14 % de 36 |
| `FRAG-C8377F041F66` | 0,72 | 2 | 197 | 07-07-2025 | HOSPITAL DOCTOR HERNAN HENRIQUEZ ARAVENA | Rodrigo Hernán | Habitación doble | sin referencia |
| `FRAG-FE74460403B4` | 0,72 | 16 | 979 | 24-07-2026 al 29-07-2026 | UNIVERSIDAD DE CHILE | BIOMERIEUX CHILE SPA | Reactivos o soluciones químicos | 60 % de 1.905 |
| `FRAG-B62015204F30` | 0,72 | 2 | 197 | 30-04-2026 | I MUNICIPALIDAD DE CONCEPCION | SERVICIOS AUDIOTEC SPA | Producción de eventos | sin referencia |
| `FRAG-4562837D7EFC` | 0,72 | 2 | 196 | 20-11-2025 | HOSPITAL COMPLEJO ASISTENCIAL PADRE LAS CASAS | Comercializadora de Insumos Medicos Cr Medical Ltd | Implantes oftálmicos | 41 % de 34 |
| `FRAG-DA38C88A8A5A` | 0,72 | 2 | 195 | 17-09-2026 | I MUNICIPALIDAD DE PADRE HURTADO | CHILE DUAL | Profesionales | sin referencia |
| `FRAG-CEB8FB55816F` | 0,72 | 2 | 195 | 31-07-2026 | I MUNICIPALIDAD DE QUILLOTA | JAM BUS SPA | Transporte urbano | sin referencia |
| `FRAG-98689E8C4D13` | 0,72 | 2 | 195 | 14-08-2026 | SERVICIO DE SALUD DEL MAULE HOSPITAL DE CURICO | Sociedad de Telemedicina APSORAD SPA | Exámenes médicos | 43 % de 21 |
| `FRAG-94152DE74996` | 0,72 | 2 | 189 | 02-04-2026 | UNIVERSIDAD DE CHILE | Comercializadora Aleffarma Ltda | Verde indocianina | 60 % de 1.919 |
| `FRAG-329D44CD88E1` | 0,71 | 2 | 186 | 23-01-2026 | ILUSTRE MUNICIPALIDAD DE MOLINA | ALEXIS ALEJANDRO RETAMAL ULLOA | Producción de eventos | sin referencia |
| `FRAG-5758C9268624` | 0,71 | 7 | 624 | 29-04-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | SOCIEDAD COMERCIALIZADORA DE INSUMOS MEDICOS CLP S.A. | Dispositivos de sujeción protésica o accesorios | 42 % de 563 |
| `FRAG-952FC13E00D2` | 0,70 | 13 | 1.045 | 24-07-2025 al 30-07-2025 | UNIVERSIDAD DE CHILE | IMPORTADORA Y EXPORTADORA CAMIR SPA | Servicios quirúrgicos | 60 % de 1.908 |
| `FRAG-73ED5015E81E` | 0,67 | 9 | 798 | 04-11-2025 al 07-11-2025 | UNIVERSIDAD DE CHILE | ARENYS MED S.A. | Servicios quirúrgicos | 60 % de 1.912 |
| `FRAG-CC50C3AE2501` | 0,67 | 11 | 838 | 30-03-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | SOCIEDAD COMERCIALIZADORA DE INSUMOS MEDICOS CLP S.A. | Dispositivos de sujeción protésica o accesorios | 42 % de 559 |
| `FRAG-A0211AD1B059` | 0,66 | 3 | 295 | 05-03-2025 al 11-03-2025 | Servicio Local de Educación Pública Aysén | SERVICIOS MEDICOS Y NEUROLOGICOS DRA. M. PAZ ORELLANA SPA | Profesionales | sin referencia |
| `FRAG-83A1B0D96390` | 0,66 | 3 | 292 | 18-03-2025 al 21-03-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | FARMACEUTICA INSUVAL S.A. | Clorhidrato de fenilefrina | 42 % de 567 |
| `FRAG-8A49C82C656F` | 0,64 | 3 | 296 | 10-02-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | WORLD MEDICAL CHILE SPA | Dispositivos de sujeción protésica o accesorios | 42 % de 567 |
| `FRAG-BE54D26CD718` | 0,64 | 3 | 293 | 02-07-2025 | SERVICIO NACIONAL ARAUCANIA SUR HOSPITAL DR ABRAHAM GODOY PENA LAUTARO | OFTAMEDICA S.A | Exámenes médicos | sin referencia |
| `FRAG-AD6DF70D7847` | 0,64 | 3 | 293 | 21-01-2025 | Hospital Villarrica | JOHNSON Y JOHNSON DE CHILE S A | Grapadoras para cierre de piel | 7 % de 42 |
| `FRAG-DD0977E7125E` | 0,64 | 7 | 592 | 06-10-2025 | UNIVERSIDAD DE CHILE | ARENYS MED S.A. | Servicios quirúrgicos | 60 % de 1.914 |
| `FRAG-43C1CDF8572F` | 0,63 | 17 | 1.133 | 30-12-2025 al 05-01-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | SOCIEDAD COMERCIALIZADORA DE INSUMOS MEDICOS CLP S.A. | Dispositivos de sujeción protésica o accesorios | 41 % de 553 |
| `FRAG-3071F2E2AB04` | 0,63 | 18 | 1.302 | 12-11-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | SOCIEDAD COMERCIALIZADORA DE INSUMOS MEDICOS CLP S.A. | Dispositivos de sujeción protésica o accesorios | 41 % de 552 |
| `FRAG-13A2206A17EB` | 0,62 | 6 | 472 | 17-12-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | STRYKER CORPORATION CHILE Y COMPANIA LIMITADA | Dispositivos de sujeción protésica o accesorios | 42 % de 564 |
| `FRAG-916CAE1C1A4E` | 0,62 | 9 | 746 | 23-02-2026 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | SOCIEDAD COMERCIALIZADORA DE INSUMOS MEDICOS CLP S.A. | Dispositivos de sujeción protésica o accesorios | 42 % de 561 |

## 8. Qué dice esto del score

El score ordena los casos con cinco señales que salen solo de las órdenes. Las cotizaciones permiten contrastarlo: si funciona, los casos con solicitudes idénticas el mismo día deberían tener valores más altos. La última columna es la probabilidad de que un caso con el patrón tenga un valor mayor que uno sin él; 0,50 significa que la señal no los distingue.

| Señal | Peso | Promedio con el patrón | Promedio sin el patrón | Separación |
|---|---|---|---|---|
| `exceso_sobre_umbral` | 0,25 | 0,58 | 0,67 | 0,41 |
| `ordenes_mismo_dia` | 0,25 | 0,93 | 0,90 | 0,57 |
| `cercania_al_tope` | 0,25 | 0,79 | 0,69 | 0,58 |
| `montos_identicos` | 0,15 | 0,88 | 0,61 | 0,70 |
| `cantidad_ordenes` | 0,10 | 0,37 | 0,49 | 0,41 |
| `score` |  | 0,75 | 0,70 | 0,65 |

| Score | Casos con cotizaciones | Con solicitudes idénticas |
|---|---|---|
| 0,6 a 0,7 | 201 | 68 (34 %) |
| 0,7 a 0,8 | 341 | 206 (60 %) |
| 0,8 a 0,9 | 65 | 47 (72 %) |
| 0,9 a 1,0 | 29 | 19 (66 %) |

La comparación solo cubre casos sobre el score mínimo, porque son los únicos con cotizaciones consultadas.

### Prioridad sin score

La revisión manual de 50 casos contra sus documentos (`docs/validacion/resultado-revision.md`) llegó a lo mismo por otro camino: más de la mitad de los casos de score bajo resultó fragmentación probable, y entre los de score alto hubo varios explicados. Las órdenes idénticas enviadas el mismo día, cada una en el tope, marcaron menos casos, pero casi todos resultaron probables. Por eso la prioridad ya no depende del score: es prioritario todo caso con al menos 2 órdenes así (columna `is_priority` de la detección), que se calcula con la descarga masiva y no necesita cotizaciones. El score queda solo para desempatar y sus pesos siguen sin calibrar. Criterios y fuentes en `docs/validacion/priorizacion.md`.

Casos prioritarios con score bajo 0,6, que el corte por score dejaba fuera (49; se muestran los 15 con más órdenes idénticas):

| Caso | Score | Órdenes | Suma (UTM) | Fechas | Organismo | Proveedor | Producto principal | Órdenes idénticas |
|---|---|---|---|---|---|---|---|---|
| `FRAG-80D5EEA9E254` | 0,59 | 5 | 350 | 17-03-2026 al 26-03-2026 | SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | INTERCONTINENTAL GROUP SPA | Radiofármaco de diagnóstico | 3 |
| `FRAG-4A7B3B05CDC6` | 0,53 | 3 | 211 | 13-05-2025 al 16-05-2025 | HOSPITAL CLINICO DE MAGALLANES DR. LAUTARO NAVARRO AVARIA | TRIMED CHILE SPA | Dispositivos prostéticos de la extremidad inferior | 2 |
| `FRAG-DF2E27AE0966` | 0,53 | 3 | 227 | 03-10-2025 al 10-10-2025 | I MUNICIPALIDAD DE SAN FERNANDO | MONTERO E HIJOS PRESTADORA DE SERVICIOS, PRODUCTORA DE EVENTOS, BANQUETERIA Y VENTA DE ARTICULOS SPA | Producción de eventos | 2 |
| `FRAG-95573F623464` | 0,54 | 3 | 239 | 25-06-2025 al 27-06-2025 | HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR | B BRAUN MEDICAL SPA | Cables de control de transductor médico | 2 |
| `FRAG-E630C4930F83` | 0,55 | 3 | 257 | 18-02-2026 al 25-02-2026 | UNIVERSIDAD DE CHILE | Juan José | Acetato de caspofungina | 2 |
| `FRAG-65FFF6C73523` | 0,53 | 3 | 211 | 13-05-2025 al 20-05-2025 | UNIVERSIDAD DE CHILE | DIFEM LABORATORIOS S A | Gluconato de clorhexidina | 2 |
| `FRAG-11B06D5240BF` | 0,57 | 8 | 323 | 22-12-2025 | SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | BECRUX LABS SPA | Cajas de medicamentos de servicios médicos de urgencia | 2 |
| `FRAG-07A5AB61797C` | 0,55 | 3 | 246 | 09-04-2025 al 15-04-2025 | UNIVERSIDAD DE CHILE | LABORATORIO SANDERSON S.A. | Solución de cloruro sódico para irrigación | 2 |
| `FRAG-D78B1AF17781` | 0,55 | 3 | 255 | 13-12-2025 al 17-12-2025 | SERVICIO DE SALUD VINA DEL MAR QUILLOTA | ALCO MEDICAL SPA | Sets de drenaje biliar por endoscopia | 2 |
| `FRAG-02458E1495EF` | 0,56 | 3 | 267 | 28-11-2025 al 05-12-2025 | I MUNICIPALIDAD DE PUERTO MONTT | PLAY GESTIÓN AUDIOVISUAL SPA | Producción de eventos | 2 |
| `FRAG-11CD0539AF42` | 0,52 | 4 | 365 | 15-04-2025 al 22-04-2025 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | Dispositivos Médicos S.p.A | Catéteres de línea arterial | 2 |
| `FRAG-B6F2C94D3E4F` | 0,52 | 4 | 257 | 17-03-2025 al 18-03-2025 | SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | DISTRIBUIDORA QUALIMED LIMITADA | Insulina | 2 |
| `FRAG-74F26686102E` | 0,56 | 3 | 265 | 13-02-2026 al 20-02-2026 | I MUNICIPALIDAD DE HUASCO | PRODUCCIONES EVENTOS CRISTIAN ALBERTO ARCOS ARAOS | Producción de eventos | 2 |
| `FRAG-8489FBD209EF` | 0,52 | 4 | 265 | 22-12-2025 al 26-12-2025 | SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | INTERCONTINENTAL GROUP SPA | Cajas de medicamentos de servicios médicos de urgencia | 2 |
| `FRAG-DF18689A5A02` | 0,57 | 3 | 280 | 08-06-2026 al 15-06-2026 | SERVICIO DE SALUD METROPOLITANA NORTE HOSPITAL SAN JOSE | COMERCIAL LBF LIMITADA | Guantes médicos de examen o para usos no quirúrgicos | 2 |

## 9. Antes del cambio de norma: el tope de 30 UTM

Hasta el 11-12-2024 el tope de la Compra Ágil era de 30 UTM (Ley 19.886, art. 7 (prohibición de fragmentar las contrataciones); DS 250 de 2004 (Hacienda), art. 13 y art. 10 bis (Compra Ágil hasta 30 UTM)). De ese período la API no entrega cotizaciones, así que no se puede ver qué se pidió ni cuántos cotizaron. Sí se puede hacer la pregunta equivalente con las órdenes, que traen sus líneas: cuántos casos tienen órdenes idénticas (mismos productos, cantidades y montos por línea) enviadas el mismo día, cada una de 27 UTM o más.

La regla de ese período marca 48.460 casos. En **3.902** hay órdenes idénticas el mismo día: 11.647 órdenes por 334.699 UTM. En 1.112 casos son tres o más. Es un patrón compatible con fragmentación, no una infracción acreditada: determinarla exige el expediente de cada compra.

Qué tan bien reemplaza este criterio a las cotizaciones se puede medir en el período actual, donde existen ambos: de los 430 casos con órdenes idénticas y cotizaciones consultadas, 283 (66 %) tienen también solicitudes idénticas el mismo día, y el criterio encuentra 83 % de los casos con ese patrón.

| Año | Casos de la regla | Con órdenes idénticas el mismo día | Con tres o más |
|---|---|---|---|
| 2020 | 2.635 | 160 (6 %) | 27 |
| 2021 | 6.803 | 338 (5 %) | 64 |
| 2022 | 11.616 | 576 (5 %) | 101 |
| 2023 | 13.460 | 1.270 (9 %) | 351 |
| 2024 | 13.946 | 1.558 (11 %) | 569 |

Los 15 organismos con más casos, de 347:

| Organismo | Casos | Órdenes idénticas | Suma (UTM) |
|---|---|---|---|
| UNIVERSIDAD DE CHILE | 894 | 3.704 | 105.521 |
| HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | 648 | 2.046 | 59.314 |
| SERVICIO DE SALUD METROPOLITANA NORTE HOSPITAL SAN JOSE | 295 | 745 | 21.464 |
| HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR | 194 | 542 | 15.547 |
| COMPLEJO ASISTENCIAL DR. SOTERO DEL RIO | 149 | 358 | 10.346 |
| HOSPITAL DOCTOR ERNESTO TORRES GALDAMES | 112 | 301 | 8.737 |
| SERVICIO DE SALUD DEL MAULE HOSPITAL DE CURICO | 77 | 210 | 6.067 |
| Hospital de Melipilla | 49 | 112 | 3.230 |
| HOSPITAL COMPLEJO ASISTENCIAL PADRE LAS CASAS | 48 | 116 | 3.365 |
| HOSPITAL PADRE ALBERTO HURTADO | 42 | 94 | 2.715 |
| I MUNICIPALIDAD VALDIVIA | 40 | 103 | 2.999 |
| HOSPITAL DE URGENCIA ASISTENCIA PUBLICA DR ALEJANDRO DEL RIO | 37 | 100 | 2.865 |
| SERVICIO DE SALUD METROPOLITANO SUR HOSP | 36 | 82 | 2.355 |
| SERVICIO DE SALUD SUR HOSPITAL SANATORIO EL PINO | 35 | 84 | 2.452 |
| SERVICIO DE SALUD VALDIVIA HOSPITAL BASE | 35 | 100 | 2.879 |

Los 20 casos con más órdenes idénticas en un mismo día:

| Caso | Score | Órdenes | Suma (UTM) | Fechas | Organismo | Proveedor | Producto principal | Idénticas |
|---|---|---|---|---|---|---|---|---|
| `FRAG-9B839A5CAC78` | 0,98 | 24 | 686 | 18-03-2020 al 19-03-2020 | DIRECCION DE LOGISTICA DE CARABINEROS | COMERCIALIZADORA DE PRODUCTOS DE ASEO RENHET SPA | Trajes, cascos o mascarillas de aislamiento quirúr | 20 |
| `FRAG-709CABDA8E2F` | 0,98 | 21 | 609 | 16-03-2024 | UNIVERSIDAD DE CHILE | MEDIPLEX S A | Accesorios para productos de administración de oxigenoterapia o sus suministros | 20 |
| `FRAG-17F6C87C28FC` | 1,00 | 20 | 574 | 05-08-2024 | UNIVERSIDAD DE CHILE | MEDIPLEX S A | Accesorios para productos de administración de oxigenoterapia o sus suministros | 20 |
| `FRAG-13A8DC824086` | 0,91 | 26 | 722 | 15-03-2024 al 23-03-2024 | UNIVERSIDAD DE CHILE | ALCON LABORATORIOS CHILE LTDA | Lentes o capuchas para cascos quirúrgicos | 19 |
| `FRAG-04798F6BC6B8` | 1,00 | 18 | 500 | 04-12-2023 | UNIVERSIDAD DE CHILE | HEMISFERIO SUR S.A. | Kits de accesorios de monitorización de electrocardiografía (ECG) | 18 |
| `FRAG-20C999FE692A` | 1,00 | 18 | 497 | 11-10-2023 | UNIVERSIDAD DE CHILE | JOHNSON Y JOHNSON DE CHILE S A | Ibuprofeno | 18 |
| `FRAG-627B30E451B0` | 0,99 | 20 | 592 | 23-09-2024 al 26-09-2024 | I MUNICIPALIDAD DE LOTA | GARMENDIA MACUS SOCIEDAD ANONIMA | Abrigos y chaquetas para hombre | 17 |
| `FRAG-D1522B08FA7F` | 0,99 | 18 | 521 | 23-01-2024 al 30-01-2024 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | COMERCIAL LBF LIMITADA | Productos de aspiración para biopsia o accesorios | 17 |
| `FRAG-3F45B6203367` | 0,91 | 27 | 740 | 18-06-2024 al 25-06-2024 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Sets de nefrostomía o accesorios | 17 |
| `FRAG-4B9B27B8303A` | 0,99 | 17 | 472 | 22-08-2023 al 29-08-2023 | UNIVERSIDAD DE CHILE | JOHNSON Y JOHNSON DE CHILE S A | Ibuprofeno | 16 |
| `FRAG-CD50AA5D5CB9` | 0,97 | 16 | 471 | 21-07-2024 | UNIVERSIDAD DE CHILE | COMERCIAL LBF LIMITADA | Vendaje de espuma | 15 |
| `FRAG-C5F27217BA7F` | 1,00 | 15 | 439 | 05-01-2024 | UNIVERSIDAD DE CHILE | MEDIPLEX S A | Accesorios para productos de administración de oxigenoterapia o sus suministros | 15 |
| `FRAG-F6F16C1DB664` | 1,00 | 15 | 426 | 20-12-2023 | UNIVERSIDAD DE CHILE | GRIFOLS CHILE S A | Inmunoglobulina G (IgG) | 15 |
| `FRAG-63F77760D4F0` | 1,00 | 15 | 425 | 16-04-2021 | I MUNICIPALIDAD DE PENCO | TELEFONICA MOVILES CHILE S.A. | Equipo de interconexión digital (DCX) de banda est | 15 |
| `FRAG-0C84D0C758A7` | 1,00 | 15 | 417 | 25-10-2023 | UNIVERSIDAD DE CHILE | GRIFOLS CHILE S A | Inmunoglobulina G (IgG) | 15 |
| `FRAG-1D520F007AE8` | 1,00 | 14 | 395 | 27-05-2022 | I MUNICIPALIDAD DE DONIHUE | VENTA, COMPRAS DE EQUIPOS & ACCESORIOS TECNOLOGICOS SPA | Computadores de escritorio | 14 |
| `FRAG-681F9FA8B0D4` | 1,00 | 14 | 382 | 18-05-2024 | UNIVERSIDAD DE CHILE | COMERCIAL MEDTRONIC CHILE LTDA | Sensores o reguladores de caudal, o componentes | 14 |
| `FRAG-52D4089BE509` | 0,95 | 15 | 415 | 29-07-2024 | UNIVERSIDAD DE CHILE | ROCHE CHILE LIMITADA | Kits para equipos médicos de campo o laboratorio, o productos relacionados | 13 |
| `FRAG-C0C80D4C3759` | 0,97 | 16 | 460 | 12-04-2024 al 18-04-2024 | HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | COMERCIAL LBF LIMITADA | Productos de aspiración para biopsia o accesorios | 13 |
| `FRAG-EADE3C0CF1C2` | 0,85 | 86 | 2.084 | 09-01-2024 al 01-02-2024 | UNIVERSIDAD DE CHILE | JOHNSON Y JOHNSON DE CHILE S A | Clorhidrato de labetalol | 12 |

Además de los límites generales, aquí pesan dos: órdenes idénticas pueden ser compras por paciente o entregas programadas, y sin cotizaciones no se sabe si se pidieron juntas o por separado.

## 10. Regla ampliada: mismo proveedor, cualquier producto

La regla principal exige el mismo producto principal. El Observatorio de ChileCompra, en cambio, cataloga como posible fragmentación compras al mismo proveedor de productos distintos el mismo día o en días cercanos (sábanas y jabón, álbumes y láminas de dibujo), y la Directiva 35/2025 habla de requerimientos de un mismo rubro. La regla `fragmentacion_compra_agil_proveedor` (`rules/proveedor/`) junta las órdenes de Compra Ágil de una unidad a un mismo proveedor, de cualquier producto, a 7 días o menos una de otra, ninguna sobre el tope y cuya suma lo supera. Es más amplia y tiene más falsos positivos: comprar varias cosas a un mismo proveedor en una semana es frecuente y legítimo.

| Tope | Período | Casos | Todas las órdenes el mismo día | Suma de dos topes o más | Score de 0,6 o más |
|---|---|---|---|---|---|
| 30 UTM | 21-02-2020 al 10-12-2024 | 112.710 | 32.615 | 28.970 | 6.755 |
| 100 UTM | 12-12-2024 al 09-10-2026 | 20.771 | 5.479 | 5.105 | 1.101 |

Contraste con las compras ágiles que el Observatorio catalogó como posible fragmentación (`docs/validacion/observatorio-fragmentacion.csv`, ver `docs/informes/validacion-externa.md`): cuántas de esas órdenes quedan en algún caso de cada regla, sin importar el score.

| Informe | Organismo | Órdenes en los datos | Regla principal | Regla ampliada |
|---|---|---|---|---|
| 0067 | CONAF | 2 | 0 | 0 |
| 0289 | Carabineros | 192 | 154 | 155 |
| 0305 | Puerto Montt | 31 | 12 | 31 |
| 0382 | Carabineros | 1 | 0 | 0 |
| 0431 | H. San José de Maipo | 2 | 0 | 2 |
| 0455 | Corp. Municipal Colina | 2 | 0 | 2 |
| 1376 | Sótero del Río | 41 | 20 | 37 |
| **Total** | | 271 | 186 | 227 |

Lo que queda fuera de la regla ampliada son compras separadas por más de 7 días o compras ágiles junto a otro procedimiento, que ninguna de las dos reglas mira.

Organismos con más casos de la regla ampliada en el período del tope vigente:

| Organismo | Casos | Órdenes | Suma (UTM) |
|---|---|---|---|
| UNIVERSIDAD DE CHILE | 1.987 | 11.180 | 599.585 |
| HOSPITAL PUERTO MONTT SERVICIO DE SALUD DEL RELONCAVI | 997 | 4.501 | 254.415 |
| SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | 862 | 4.667 | 215.975 |
| SERVICIO DE SALUD METROPOLITANA NORTE HOSPITAL SAN JOSE | 630 | 2.602 | 181.201 |
| HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | 564 | 2.634 | 163.459 |
| SERVICIO DE SALUD OCCIDENTE HOSPITAL SAN JUAN DE DIOS | 485 | 2.520 | 109.296 |
| COMPLEJO ASISTENCIAL DR.VICTOR RIOS RUIZ | 460 | 1.884 | 92.239 |
| HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR | 414 | 2.307 | 99.150 |
| SERVICIO NACIONAL DE SALUD HOSPITAL CARLOS VAN BUREN | 320 | 1.381 | 58.882 |
| SERVICIO DE SALUD VINA DEL MAR QUILLOTA | 319 | 1.459 | 69.453 |
| HOSPITAL DOCTOR ERNESTO TORRES GALDAMES | 317 | 1.395 | 75.861 |
| SERVICIO DE SALUD DEL MAULE HOSPITAL DE CURICO | 313 | 1.350 | 54.786 |
| SERVICIO DE SALUD METROPOLITANO SUR HOSP | 311 | 1.093 | 55.268 |
| DIRECCION DE LOGISTICA DE CARABINEROS | 302 | 1.341 | 54.918 |
| HOSPITAL PADRE ALBERTO HURTADO | 294 | 1.325 | 53.465 |

Esta regla sirve para cobertura, no para priorizar: el score se calcula con las mismas señales de la regla principal, que no fueron pensadas para compras de productos distintos, y deja bajo 0,6 a casi todos los casos que el Observatorio catalogó. Sus casos no tienen expediente ni cotizaciones consultadas todavía.

## 11. Límites

- De los 938 casos con score alto, 301 no tienen ninguna cotización consultada y 31 tienen solo parte: la orden no nombra su cotización, o es de 2024 y la API no la tiene. No por eso son más débiles.
- Dos cotizaciones cuentan como idénticas solo si coinciden productos, cantidades y unidades. Una compra dividida en partes desiguales no se detecta así.
- Los códigos de producto los elige quien publica y a veces no describen lo pedido; la coincidencia es de lo que se registró, no de lo que se entregó.
- Solo se revisan casos con un mismo proveedor y un mismo producto principal.
- Los pesos del score no están calibrados contra casos confirmados; solo desempatan.
- La prioridad se validó con 50 casos revisados por una sola persona, que además construyó las reglas: la precisión de cada lista tiene intervalos amplios.
- Los nombres aparecen como los publica ChileCompra.
