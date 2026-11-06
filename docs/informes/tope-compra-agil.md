# Órdenes de Compra Ágil justo bajo el tope

Fuente de los datos: Dirección ChileCompra. Se reproduce con `uv run cpi report-bunching`.

> Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.

## 1. Resumen

Con el tope de 100 UTM, 29.923 órdenes de Compra Ágil están entre 95,0 y 100,0 UTM. Las cuatro bandas anteriores del mismo ancho tienen en promedio 14.193 cada una: la banda pegada al tope tiene 2,1 veces lo que tendría si siguiera esa tendencia, unas 15.730 órdenes de más.

El amontonamiento sigue al tope: estaba bajo las 30 UTM mientras ese fue el límite y pasó a estar bajo las 100 UTM cuando la norma cambió. Es un patrón compatible con compras ajustadas al tope; no identifica órdenes ni acredita fragmentación.

## 2. Cómo se mide

- Órdenes de tipo `AG`, no canceladas, por el total con impuestos convertido a UTM del mes de envío: el mismo monto que usa la regla.
- El rango bajo el tope se divide en bandas de 5 % del tope.
- Lo esperado en la última banda es el promedio de las 4 anteriores. Es una referencia simple: supone que, sin tope, la cantidad de órdenes no cambiaría bruscamente de una banda a la siguiente.

## 3. El amontonamiento sigue al tope

Cada fila mide la misma banda en los dos períodos. Sobre el tope vigente no puede haber órdenes de Compra Ágil, así que la banda de un tope mayor no existe antes de que rija.

| Banda (UTM) | Tope 30 UTM (01-01-2020 a 11-12-2024) | Tope 100 UTM (12-12-2024 a hoy) |
|---|---|---|
| Entre 28,5 y 30,0 | 162.101 órdenes, 2,2 veces lo esperado | 17.333 órdenes, 1,0 veces lo esperado |
| Entre 95,0 y 100,0 | no permitida | 29.923 órdenes, 2,1 veces lo esperado |

## 4. Distribución bajo el tope de 100 UTM

| Banda (UTM) | Órdenes | |
|---|---|---|
| Entre 50,0 y 55,0 | 20.209 | ████████████████████ |
| Entre 55,0 y 60,0 | 18.851 | ███████████████████ |
| Entre 60,0 y 65,0 | 15.405 | ███████████████ |
| Entre 65,0 y 70,0 | 15.720 | ████████████████ |
| Entre 70,0 y 75,0 | 14.475 | ███████████████ |
| Entre 75,0 y 80,0 | 13.005 | █████████████ |
| Entre 80,0 y 85,0 | 13.493 | ██████████████ |
| Entre 85,0 y 90,0 | 14.779 | ███████████████ |
| Entre 90,0 y 95,0 | 15.495 | ████████████████ |
| Entre 95,0 y 100,0 | 29.923 | ██████████████████████████████ |

## 5. Organismos

Organismos con al menos 150 órdenes entre 75 y 100 UTM, ordenados por cuánto supera la última banda a lo esperado. Se muestran 20 de 116; en 116 la última banda supera lo esperado.

| Organismo | Sector | Órdenes entre 95,0 y 100,0 UTM | Esperadas | Veces lo esperado |
|---|---|---|---|---|
| SERVICIO LOCAL DE EDUCACIÓN PÚBLICA DE CHILOÉ | Sin clasificar | 241 | 20 | 11,9 |
| SERVICIO DE SALUD SUR HOSPITAL SANATORIO EL PINO | Salud | 302 | 50 | 6,1 |
| SERVICIO DE SALUD DEL LIBERTADOR B O'HIGGINS HOSPITAL REG RANCAGUA | Salud | 330 | 58 | 5,7 |
| HOSPITAL COMPLEJO ASISTENCIAL PADRE LAS CASAS | Otros | 288 | 60 | 4,8 |
| Hospital Villarrica | Salud | 223 | 52 | 4,3 |
| HOSPITAL CLINICO METROPOLITANO DE LA FLORIDA DOCTORA ELOISA DIAZ | Salud | 907 | 225 | 4,0 |
| SERVICIO DE SALUD NORTE HOSPITAL ROBERTO DEL RIO | Salud | 118 | 30 | 3,9 |
| CORP MUNICIPAL DE EDUC SALUD CULTURA Y RECREACION DE LA FLORIDA | Municipalidades | 106 | 28 | 3,9 |
| SERVICIO DE SALUD DEL MAULE HOSPITAL DE LINARES | Salud | 73 | 19 | 3,8 |
| SERVICIO DE SALUD METROPOLITANA NORTE HOSPITAL SAN JOSE | Salud | 1.176 | 315 | 3,7 |
| SERVICIO DE SALUD METROPOLITANO SUR HOSP | Salud | 406 | 110 | 3,7 |
| HOSPITAL PUERTO MONTT SERVICIO DE SALUD DEL RELONCAVI | Salud | 1.300 | 388 | 3,3 |
| HOSPITAL CLINICO HERMINDA MARTIN | Salud | 78 | 24 | 3,2 |
| I MUNICIPALIDAD DE SANTIAGO | Municipalidades | 94 | 31 | 3,1 |
| I MUNICIPALIDAD DE NUNOA | Municipalidades | 67 | 22 | 3,0 |
| I MUNICIPALIDAD DE RENGO | Municipalidades | 159 | 54 | 2,9 |
| SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | Salud | 700 | 238 | 2,9 |
| HOSPITAL DOCTOR ERNESTO TORRES GALDAMES | Salud | 402 | 139 | 2,9 |
| SERVICIO DE SALUD ANTOFAGASTA HOSP C CIS | Salud | 103 | 36 | 2,9 |
| FONDO HOSPITAL DE LA DIRECCION DE PREVISION DE CARABINEROS DE CHILE | FFAA | 97 | 34 | 2,8 |

## 6. Relación con los casos

De las 29.923 órdenes entre 95,0 y 100,0 UTM, 4.977 (17 %) forman parte de algún caso de la regla de fragmentación. El resto son órdenes pegadas al tope que no se repiten con el mismo proveedor y producto dentro de la ventana de la regla.

## 7. Límites

- Un tope siempre produce algo de amontonamiento legítimo: una compra que costaría poco más se negocia o se ajusta para caber, y los presupuestos disponibles suelen fijarse en cifras redondas.
- La referencia de las bandas anteriores es gruesa. Sirve para comparar organismos y períodos, no para contar órdenes irregulares.
- Un organismo puede aparecer arriba por un solo tipo de compra recurrente de precio cercano al tope.
- Los nombres aparecen como los publica ChileCompra.
