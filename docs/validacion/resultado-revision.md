# Resultado de la revisión manual

Se regenera con `uv run cpi review-score` a partir de `docs/validacion/muestra-revision.csv`. Probable es la parte de los casos revisados que el revisor consideró fragmentación probable después de leer los documentos; el intervalo es de 95 % (Wilson). La tanda 1 son 4 casos por estrato y la muestra completa 10: con tan pocos casos el margen es amplio, sirve para comparar estratos, no para dar una cifra exacta.

| Estrato | Muestra | Revisados | Probable | Explicada | Indeterminada | Probable (%) | Intervalo 95 % |
|---|---|---|---|---|---|---|---|
| Solicitudes idénticas el mismo día, con agravantes | 10 | 10 | 9 | 1 | 0 | 90 % | 60 a 98 % |
| Solicitudes idénticas el mismo día, sin explicación visible | 10 | 10 | 10 | 0 | 0 | 100 % | 72 a 100 % |
| Un solo oferente y presupuestos en el tope, sin solicitudes idénticas | 10 | 10 | 7 | 2 | 1 | 70 % | 40 a 89 % |
| Solo en la regla ampliada (mismo proveedor, productos distintos) | 10 | 10 | 1 | 8 | 1 | 10 % | 2 a 40 % |
| Control: casos de la regla principal con score bajo 0,6 | 10 | 10 | 6 | 3 | 1 | 60 % | 31 a 83 % |

## Qué señal separa mejor

Sobre los casos revisados de la regla principal (la regla ampliada no tiene score en ella). La muestra se sorteó por estratos y dos de ellos exigen solicitudes idénticas, así que estas cifras comparan señales; no son la precisión en toda la población.

| Señal | Marcados | Probable entre los marcados | Intervalo 95 % | Probable entre los demás |
|---|---|---|---|---|
| Score de 0,6 o más | 30 | 26 (87 %) | 70 a 95 % | 6 de 10 (60 %) |
| Órdenes idénticas el mismo día, cada una en el tope (`is_priority`) | 20 | 19 (95 %) | 76 a 99 % | 13 de 20 (65 %) |

## Clasificación automática contra la revisión

Niveles de `fragmentation_case_classes.parquet` (versión 1) de los casos revisados de la regla principal. La clasificación usa las mismas señales que guiaron la revisión, así que mide coherencia con ella, no un acierto independiente.

| Nivel | Casos | Probable | Explicada | Indeterminada |
|---|---|---|---|---|
| Patrón fuerte | 27 | 25 | 2 | 0 |
| Patrón compatible | 2 | 2 | 0 | 0 |
| Explicación visible | 0 | 0 | 0 | 0 |
| Sin evidencia suficiente | 11 | 5 | 4 | 2 |
