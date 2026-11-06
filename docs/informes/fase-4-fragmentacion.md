# Fase 4 — Regla de fragmentación de Compra Ágil: primeros resultados

Fecha: 11-10-2026. Datos: órdenes de Compra Ágil enviadas entre 2020 y el 09-10-2026 (4.011.548 órdenes). Fuente de los datos: Dirección ChileCompra.

> Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.

Se reproduce con:

```
uv run cpi build
uv run cpi detect
uv run cpi dossier --top 20
```

## 1. Qué detecta la regla

Un caso es una serie de órdenes de Compra Ágil que cumplen todo lo siguiente:

- misma unidad de compra, mismo proveedor y mismo producto principal (código ONU de la línea de mayor monto);
- cada orden enviada a 7 días o menos de la anterior;
- ninguna orden sobre el tope vigente a su fecha;
- la suma supera ese tope.

La regla tiene dos versiones, definidas en `rules/`:

| Versión | Vigencia | Tope | Norma |
|---|---|---|---|
| 1 | hasta el 11-12-2024 | 30 UTM | Ley 19.886 art. 7; DS 250 art. 13 y 10 bis (cita por contrastar con el texto oficial) |
| 2 | desde el 12-12-2024 | 100 UTM | Ley 19.886 art. 7 inc. 2; DS 661 art. 16; Ley 18.575 art. 62 N°7 |

El monto es el total de la orden con impuestos, en UTM del mes de envío. Se excluyen las órdenes con fecha de cancelación o en estado "Cancelacion solicitada".

## 2. Cuántos casos

| | Versión 1 (30 UTM) | Versión 2 (100 UTM) |
|---|---|---|
| Órdenes de Compra Ágil en el período | 2.676.349 | 1.335.199 |
| Casos | 48.460 | 9.697 |
| Órdenes en casos | 149.942 | 33.926 |
| Monto en casos | $181.024 millones | $133.230 millones |
| Unidades de compra con casos | 2.411 | 1.015 |
| Casos de solo dos órdenes | 30.253 | 5.484 |
| Casos con todas las órdenes el mismo día | 21.805 | 4.203 |
| Mediana de la suma por caso | 49,5 UTM | 159,1 UTM |
| Casos con score de 0,6 o más | 5.486 | 938 |

La mayoría de los casos es débil: más de la mitad tiene solo dos órdenes y la mediana del score es 0,3. El número total de casos no mide cuánta fragmentación hay; mide cuántas series cumplen la definición. El score ordena cuáles revisar primero.

Casos por año de la primera orden:

| Año | Casos | Monto (millones de pesos) |
|---|---|---|
| 2020 | 2.635 | 7.742 |
| 2021 | 6.803 | 19.777 |
| 2022 | 11.616 | 38.235 |
| 2023 | 13.460 | 53.505 |
| 2024 | 14.118 | 63.875 |
| 2025 | 5.942 | 80.346 |
| 2026 (hasta octubre) | 3.583 | 50.772 |

Al subir el tope a 100 UTM los casos bajan a menos de la mitad, pero cada uno involucra más dinero.

## 3. Cómo se ordenan

El score va de 0 a 1 y es la suma ponderada de cinco señales. Los pesos son iniciales y no están calibrados contra casos confirmados.

| Señal | Peso | Qué mide |
|---|---|---|
| Exceso sobre el umbral | 0,25 | Cuánto supera la suma al tope; llega a 1 con 5 veces el tope |
| Órdenes el mismo día | 0,25 | Proporción de órdenes enviadas el mismo día que otra del caso |
| Cercanía al tope | 0,25 | Proporción de órdenes con al menos el 90 % del tope |
| Montos idénticos | 0,15 | Proporción de órdenes con el mismo monto que otra del caso |
| Cantidad de órdenes | 0,10 | Llega a 1 con 10 órdenes |

## 4. Casos con mayor score bajo el tope de 100 UTM

| Caso | Score | Órdenes | Suma (UTM) | Fechas | Unidad de compra | Proveedor | Producto principal |
|---|---|---|---|---|---|---|---|
| FRAG-C9B9695DCCF1 | 1,00 | 12 | 1.146 | 17-04-2025 | Hospital Clínico U. de Chile, Unidad de Medicamentos | Takeda Chile SpA | Enzimas |
| FRAG-B9EC296608D2 | 1,00 | 12 | 1.139 | 17 al 23-06-2025 | Hospital Clínico U. de Chile, Insumos Clínicos | Comercial Medtronic Chile Ltda. | Grapadoras para cierre de piel |
| FRAG-FDA0193F523D | 1,00 | 10 | 996 | 22 y 23-09-2026 | Hospital Clínico U. de Chile, Insumos Clínicos | Central de Compras del Extrasistema S.A. | Láser quirúrgicos o accesorios |
| FRAG-AC4E90942342 | 0,97 | 9 | 893 | 12 al 19-03-2025 | Hospital San José | Grifols Chile S.A. | Reactivos o soluciones químicas |
| FRAG-E38D90E7CF38 | 0,97 | 13 | 1.226 | 02-07-2025 | Hospital Clínico U. de Chile, Insumos Clínicos | Comercial LBF Limitada | Vendaje de espuma |
| FRAG-20DB271538F7 | 0,97 | 7 | 700 | 20-02-2025 | Hospital de Lebu | S.G.C Diesel Ltda. | Vehículos de servicio |
| FRAG-CD16A779DD79 | 0,97 | 7 | 689 | 12-08-2025 | Hospital Clínico Metropolitano de La Florida, medicamentos | CSL Behring SpA | Albúmina humana |
| FRAG-3EBEF9CA8287 | 0,97 | 7 | 673 | 23-06-2025 | Hospital de Villarrica | Soc. Distribuidora Comercial e Inversiones Laura Care Ltda. | Botones de acceso gástrico |

Los nombres vienen tal como los publica ChileCompra. El expediente de cada caso (`data/dossiers/<caso>.json` y `.md`) trae las órdenes con su enlace a Mercado Público, la cotización de origen cuando se pudo extraer, las señales con su aporte y los archivos de origen con su huella.

**Lo que estos casos tienen en común.** Casi todos son compras hospitalarias de medicamentos e insumos clínicos. Ahí hay explicaciones legítimas frecuentes que la regla no puede ver: productos de proveedor único, compras por paciente y urgencias. Por eso el atenuante "proveedor único o compra por paciente" está en todos los expedientes como pendiente de verificación documental.

**El caso que se aparta de ese perfil** es el del Hospital de Lebu: siete órdenes el mismo día, cada una por exactamente 100,00 UTM, al mismo proveedor, por un servicio de vehículos y no por un producto clínico. Sigue siendo un indicio que requiere revisar las siete cotizaciones y sus fundamentos.

## 5. Dónde se concentran los casos de score alto (versión 2, score ≥ 0,6)

| Unidad de compra | Organismo | Casos | Suma (UTM) | Proveedores distintos |
|---|---|---|---|---|
| Insumos Clínicos | Hospital Clínico U. de Chile | 232 | 116.953 | 63 |
| Unidad de Medicamentos | Hospital Clínico U. de Chile | 119 | 39.639 | 36 |
| Hospital San José | Servicio de Salud Metropolitana Norte, Hospital San José | 70 | 34.838 | 32 |
| Insumos y otros | Hospital Clínico Metropolitano de La Florida | 54 | 30.486 | 20 |
| Medicamentos, oxígeno y trauma | Hospital Clínico Metropolitano de La Florida | 53 | 21.415 | 28 |
| Bienes y Servicios | Hospital Puerto Montt, Servicio de Salud del Reloncaví | 50 | 22.696 | 20 |

De los 938 casos de score alto, 485 son del sector salud y 363 de "Gobierno central y universidades"; de estos últimos, 357 corresponden a la Universidad de Chile, casi todos de su Hospital Clínico.

## 6. Límites

- **Atenuantes sin evaluar.** Ninguna excepción que reconoce el Observatorio (programación por etapas, entregas parciales, contingencias) se puede comprobar con la descarga masiva. Todos los casos las llevan como pendientes.
- **"Mismo objeto" es aproximado.** Se usa el producto principal de la orden. Dos compras del mismo requerimiento con distinto código quedan fuera, y dos compras distintas con el mismo código genérico quedan juntas.
- **Solo mismo proveedor.** La fragmentación repartida entre proveedores distintos no se detecta todavía.
- **Sin cotizaciones.** No se sabe cuántos proveedores cotizaron en cada orden; eso llega con la API de Compra Ágil (Fase 5).
- **Pesos sin calibrar** y cita normativa de la versión 1 sin contrastar.
- **Microcompra (2018–2022)** queda fuera: su tope legal no está verificado.
