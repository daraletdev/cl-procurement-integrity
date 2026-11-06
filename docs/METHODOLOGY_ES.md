[English version](METHODOLOGY.md)

# Metodología

Cómo `cl-procurement-integrity` convierte los datos públicos de Mercado Público en casos de fragmentación, y cuánto se puede confiar en cada cifra.

> Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.

---

## 1. Fuentes

| Fuente | Qué entrega | Para qué se usa |
|---|---|---|
| Descarga masiva mensual de órdenes de compra (`transparenciachc.blob.core.windows.net/oc-da/`) | Una fila por **línea de orden**, 79–80 columnas, desde 2018-01 | Todas las órdenes, montos, unidades de compra, proveedores y productos |
| API Compra Ágil v2 (`api2.mercadopublico.cl`) | Solicitud de cotización: productos pedidos, presupuesto y la oferta de cada proveedor | Señales de solicitud en los casos |
| API clásica (`api.mercadopublico.cl`) | Detalle de órdenes y licitaciones | Expedientes |
| Serie mensual de UTM (mindicador.cl), versionada en `dbt/seeds/utm_monthly.csv` | Valor en pesos de la UTM por mes | Convertir montos a UTM |

Los archivos masivos vienen en Windows-1252, separados por `;`, con coma decimal y saltos de línea dentro de los campos. ChileCompra republica meses antiguos, así que la ingesta compara el ETag y registra cada extracción en `_extraction.json`.

Las API se usan dentro del límite oficial de 10.000 peticiones diarias por ticket. Los clientes llevan un presupuesto persistido de 9.000 al día y solo permiten cargas masivas entre las 22:00 y las 07:00, hora de Chile.

## 2. Modelo de datos

Bronze se guarda tal como llega, como texto. dbt construye las capas tipadas sobre DuckDB:

- `silver.orders` (16.892.897) y `silver.order_lines` (45.694.036).
- **La clave de la orden es `ID`, no `Codigo`**: 144 códigos corresponden a dos órdenes distintas.
- `gold.fct_purchase_orders`: una fila por orden, con
  - `total_amount_clp`;
  - la UTM del mes de envío;
  - `total_amount_utm`;
  - el producto principal, que es la línea de mayor monto neto.
- `gold.fct_quotations`: una fila por solicitud de Compra Ágil, con un `request_key` que identifica solicitudes idénticas (mismos productos, cantidades y unidades).

Los tests de dbt revisan:

- unicidad y no nulos;
- fechas válidas;
- montos positivos, con las excepciones conocidas documentadas;
- que las líneas cuadren con el total de la orden.

**El tope se mide sobre el total de la orden con impuestos.** Con ese monto casi ninguna orden de Compra Ágil supera las 30 UTM antes del 12-12-2024 ni las 100 UTM después, lo que indica que es el monto que controla la plataforma.

## 3. Marco legal

| Período | Tope de Compra Ágil | Norma |
|---|---|---|
| 01-01-2020 a 11-12-2024 | 30 UTM | Ley 19.886 art. 7; DS 250 art. 13 (prohíbe fragmentar) y art. 10 bis (Compra Ágil) |
| Desde el 12-12-2024 | 100 UTM | Ley 19.886 art. 7 inc. 2; DS 661 art. 16; Ley 18.575 art. 62 N°7 |

Las reglas se evalúan según la **fecha de la compra**: cada orden se mide con el tope y la norma vigentes cuando se envió.

El Observatorio ChileCompra reconoce tres excepciones: programación por etapas fundada, entregas parciales previstas y contingencias acreditadas. Solo se pueden revisar en el expediente de la compra, así que todos los casos las listan como pendientes de verificación documental.

## 4. Regla principal

`rules/fragmentacion-compra-agil-v1.yaml` (30 UTM) y `-v2.yaml` (100 UTM). Un caso es una serie de órdenes de Compra Ágil que cumplen todo esto:

1. Comparten unidad de compra, proveedor y producto principal.
2. Cada una se envió 7 días o menos después de la anterior.
3. Ninguna está cancelada ni supera el tope.
4. Son al menos 2 órdenes y su suma supera el tope.

Resultado: 48.460 casos con la v1 y 9.697 con la v2.

**Score** (de 0 a 1). Los pesos son de criterio, no están calibrados:

| Señal | Peso | Mide |
|---|---|---|
| Exceso sobre el tope | 0,25 | Cuánto supera la suma al tope (1 con 5 veces el tope) |
| Órdenes el mismo día | 0,25 | Proporción de órdenes enviadas el mismo día que otra del caso |
| Cercanía al tope | 0,25 | Proporción de órdenes en el 90 % del tope o más |
| Montos idénticos | 0,15 | Proporción de órdenes con el mismo monto que otra |
| Cantidad de órdenes | 0,10 | Llega a 1 con 10 órdenes |

**Prioridad.** Un caso es prioritario si 2 o más de sus órdenes son idénticas (productos, cantidades y montos por línea) y se enviaron el mismo día, cada una en el 90 % del tope o más. Hay 682 casos prioritarios con la v2 y 3.902 con la v1. La prioridad ordena la lista; el score solo desempata.

El criterio salió de la revisión manual: fue la señal que mejor separó los casos probables de los explicados (`docs/validacion/priorizacion.md`).

## 5. Niveles de evidencia

`cpi classify` asigna a cada caso de la regla principal un nivel y las señales que lo justifican. Los niveles se revisan en este orden:

1. **Explicación visible**: la mitad o más de las órdenes nombran pacientes (*paciente*, *pcte* o *ficha*). Antes se borra "ficha técnica", la hoja de un producto. Comprar por paciente es una razón habitual y legítima para comprar por partes.
2. **Patrón fuerte**: cualquiera de estas señales.
   - Prioridad (órdenes idénticas el mismo día en el tope).
   - Solicitudes idénticas publicadas el mismo día, cada una con presupuesto en el tope. Se excluyen las que piden una unidad de cada producto, porque son listas de precios.
   - Texto que nombra el tope ("100 UTM", "30 UTM") en una orden o en su solicitud.
3. **Patrón compatible**: órdenes idénticas el mismo día con cualquier monto, órdenes idénticas en días distintos o solicitudes idénticas en cualquier día.
4. **Sin evidencia suficiente**: ninguna de las anteriores.

| Nivel | v2 | v1 |
|---|---|---|
| Patrón fuerte | 916 | 5.257 |
| Patrón compatible | 1.650 | 8.497 |
| Explicación visible | 206 | 909 |
| Sin evidencia suficiente | 6.925 | 33.797 |

Las señales de solicitud solo existen para los casos cuyas cotizaciones se bajaron por la API: 637 de los 938 casos v2 con score ≥ 0,6. La API no tiene las solicitudes de 2024, así que la v1 depende solo de las señales de las órdenes.

## 6. Reglas amplias y screens

- **Regla por proveedor** (`rules/proveedor/`): misma unidad y proveedor, cualquier producto, 7 días. Da 20.771 casos con la v2. Sirve para medir cobertura contra los casos publicados por el Observatorio, no para ordenar.
- **Regla anual** (`rules/anual/`, Directiva 35/2025): misma unidad, proveedor y clase de producto en el año calendario, al menos 3 órdenes en 3 meses y suma sobre 100 UTM. Da 5.524 casos en 2026.
- **Amontonamiento bajo el tope** (`cpi report-bunching`): órdenes por banda de 5 % bajo el tope, comparadas con el promedio de las cuatro bandas anteriores. No identifica órdenes. Muestra si las compras se ajustan al tope, por período y por organismo.

## 7. Validación

| Control | Resultado | Qué significa |
|---|---|---|
| Muestra 1: 50 casos en 5 estratos, registros y anexos cuando se pudieron bajar | Score ≥ 0,6: 26/30 probables; prioridad 19/20 | Compara señales; la muestra favorece a los estratos fuertes |
| Muestra 2: 20 prioritarios y 20 no prioritarios con score ≥ 0,6, al azar, solo registros | 18/20 (90 %, IC 95 % 70–97 %) contra 15/20 (75 %, 53–89 %) | La prioridad ordena mejor que el score solo |
| Niveles de evidencia contra los 80 casos revisados | Fuerte: 50/54 probables (93 %); compatible: 8/11; 7 probables quedan sin evidencia suficiente | Coherencia con la revisión, no acierto independiente |
| Casos de fragmentación publicados por el Observatorio | La regla principal pone 186 de 271 órdenes en un caso; la regla por proveedor, 227 | Las que faltan están separadas por más de 7 días o son de productos distintos |

**Límites de la revisión.**

- Los veredictos se redactaron con un asistente de IA a partir de los registros públicos.
- La autora contrastó 10 de los 40 veredictos de la muestra 2 con las páginas de Mercado Público (dos órdenes por caso) y confirmó los 10. Corrigió o completó el motivo de cuatro, sin cambiar el veredicto. Los demás siguen como propuesta (columna `revisor`).
- Quien redactó los veredictos veía el estrato de cada caso.
- Los anexos solo se pueden abrir a mano: el portal usa reCAPTCHA y bloquea el acceso rápido. La muestra 2 se leyó sin ellos.

El protocolo está en `docs/validacion/protocolo-revision.md`.

**En curso.** Etiquetas externas del panel de alertas del Observatorio: unas 25.000 órdenes de Compra Ágil, cada una con la respuesta del organismo (acepta la corrección, la acepta en parte o la rechaza).

## 8. Trazabilidad

El expediente de cada caso (`cpi dossier`, en JSON y Markdown) trae:

- las órdenes, con enlaces a Mercado Público;
- la regla, su versión y la norma vigente;
- cada señal y su peso;
- las excepciones pendientes de verificación;
- el vecindario del caso en el grafo;
- esta advertencia metodológica.

Cada informe indica el comando que lo regenera.

## 9. Límites conocidos

- **Producto principal.** Es la línea de mayor monto. Una compra dividida en productos distintos de una misma necesidad solo la ve la regla por proveedor.
- **Ventana de 7 días.** No capta divisiones repartidas en semanas. Se probaron ventanas de 14 y 30 días: agregaron casos sin capturar ninguno etiquetado más.
- **Microcompra** (`MC`, 2018–2022) no tiene regla, porque su base legal no está verificada.
- **Un solo oferente.** Es lo común en Compra Ágil (53 % de las solicitudes consultadas). No se usa como señal de fragmentación.
- **Nombres.** Los nombres de compradores y proveedores aparecen como los publica ChileCompra. Un patrón en un caso no es una acusación contra ninguna persona ni empresa.
