# Resultado de la segunda revisión

Se regenera con `uv run cpi review-score` a partir de `docs/validacion/muestra-revision-2.csv`. Probable es la parte de los casos revisados que el revisor consideró fragmentación probable después de leer los documentos; el intervalo es de 95 % (Wilson). Segunda muestra: 20 casos prioritarios (con cualquier score) y 20 con score de 0,6 o más que no son prioritarios, sorteados al azar dentro de cada grupo, sin exigir cotizaciones y sin repetir casos de la primera muestra. La tanda 1 son 10 por grupo. Dentro de cada grupo, la parte probable estima la precisión de ese grupo en la población de la regla vigente.

| Estrato | Muestra | Revisados | Probable | Explicada | Indeterminada | Probable (%) | Intervalo 95 % |
|---|---|---|---|---|---|---|---|
| Prioritarios (`is_priority`), con cualquier score | 20 | 20 | 18 | 1 | 1 | 90 % | 70 a 97 % |
| Score de 0,6 o más, no prioritarios | 20 | 20 | 15 | 3 | 2 | 75 % | 53 a 89 % |

## Qué señal separa mejor

Sobre los casos revisados de la regla principal (la regla ampliada no tiene score en ella). Como la muestra no se sortea entre todos los casos, las filas de los demás no estiman una población.

| Señal | Marcados | Probable entre los marcados | Intervalo 95 % | Probable entre los demás |
|---|---|---|---|---|
| Score de 0,6 o más | 39 | 32 (82 %) | 67 a 91 % | 1 de 1 (100 %) |
| Órdenes idénticas el mismo día, cada una en el tope (`is_priority`) | 20 | 18 (90 %) | 70 a 97 % | 15 de 20 (75 %) |

## Clasificación automática contra la revisión

Niveles de `fragmentation_case_classes.parquet` (versión 1) de los casos revisados de la regla principal. La clasificación usa las mismas señales que guiaron la revisión, así que mide coherencia con ella, no un acierto independiente.

| Nivel | Casos | Probable | Explicada | Indeterminada |
|---|---|---|---|---|
| Patrón fuerte | 27 | 25 | 0 | 2 |
| Patrón compatible | 9 | 6 | 2 | 1 |
| Explicación visible | 2 | 0 | 2 | 0 |
| Sin evidencia suficiente | 2 | 2 | 0 | 0 |
