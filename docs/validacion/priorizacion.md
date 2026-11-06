# Priorización de casos de fragmentación

Decisión del 03-11-2026. Reemplaza el corte por score (≥ 0,6) como criterio para elegir qué casos se revisan primero, qué cotizaciones se bajan y qué casos encabezan el informe.

Los casos son indicios estadísticos, no prueba de fraude ni una determinación legal. Cada caso requiere verificación documental independiente.

## Qué se decidió

1. **Un caso es prioritario (`is_priority`)** si tiene al menos dos órdenes idénticas enviadas el mismo día y cada una está en el 90 % del tope o más. Idénticas significa mismos productos, mismas cantidades y mismo monto neto por línea.
   - Constantes: `PRIORITY_IDENTICAL_ORDERS = 2` y `NEAR_THRESHOLD = 0.9` en `detection/fragmentation.py`.
   - Solo usa la descarga masiva, así que cubre todos los años y los dos topes (30 y 100 UTM), con o sin cotizaciones bajadas.
   - `identical_orders` guarda el tamaño del grupo más grande; `identical_same_day` queda por orden.
2. **La prioridad es ordinal, no una probabilidad.** Un caso prioritario va antes que uno que no lo es. Dentro de cada grupo se ordena por score.
3. **El score queda solo para desempatar.** Sus pesos no se recalibran por regresión: con 40 casos etiquetados de la regla principal no alcanza, y la guía de OCP recomienda no tomar pesos de otro contexto sin validarlos.
4. **Las cargas de API siguen usando score ≥ 0,6 por defecto.** `cpi fetch-quotations --priority` y `cpi fetch-classic --priority` bajan los casos prioritarios con cualquier score.

## Evidencia propia

Revisión manual de 50 casos contra sus anexos (`docs/validacion/muestra-revision.csv`). Los veredictos son una propuesta de un solo revisor y están pendientes de confirmar. Los 40 casos de la regla principal se comparan así (`uv run cpi review-score`):

| Señal | Marcados | Probable entre los marcados | Intervalo 95 % | Probable entre los demás |
|---|---|---|---|---|
| Score de 0,6 o más | 30 | 26 (87 %) | 70 a 95 % | 6 de 10 (60 %) |
| `is_priority` | 20 | 19 (95 %) | 76 a 99 % | 13 de 20 (65 %) |

Otras señales que salen de la descarga masiva quedaron entre 82 y 91 %, cerca de la tasa base de la muestra (80 %):
- mismas cantidades cualquier día;
- todas las órdenes el mismo día;
- la mitad de las órdenes en el tope;
- suma sobre dos veces el tope.

El texto que nombra el tope dentro de la orden no marcó ninguno de los casos etiquetados.

Razones para elegir esta señal y no otra:
- Es la de mayor precisión. Precisión es la métrica que importa para priorizar, porque los casos no marcados no son negativos confirmados.
- Es binaria y se explica con una frase.
- Coincide con la definición que usa la literatura: la misma compra, dividida y bajo el tope.
- No depende de pesos sin calibrar.

## Límites

- **La muestra está sesgada a favor de la señal.** Dos de los cinco estratos exigían solicitudes idénticas, así que 95 % compara señales y no es la precisión en la población.
- **Un solo revisor**, sin acuerdo entre revisores medido.
- **Intervalos anchos**: con 20 casos marcados, el límite inferior es 76 %.
- **Hay patrones que la señal no ve**: compras repartidas entre días o entre productos del mismo rubro, como las que cataloga el Observatorio (ver `observatorio-fragmentacion.csv`). La regla ampliada y la anual cubren esos patrones, pero no priorizan.

## Cómo se ha hecho antes

- **Open Contracting Partnership**, *Red Flags in Public Procurement* (2024).
  - El indicador R011, "contract splitting", es casi igual a esta regla: mismo comprador, misma categoría, período corto y montos justo bajo el umbral.
  - Recomienda validar cada bandera con casos conocidos, documentar los pesos y no reutilizar pesos de otros países. El índice CRI de Fazekas deriva los pesos por regresión, algo que exige un conjunto etiquetado grande.
  - https://www.open-contracting.org/resources/red-flags-in-public-procurement-a-guide-to-using-data-to-detect-and-mitigate-risks/
- **Palguta y Pertold (2017)**, *Manipulation of Procurement Contracts: Evidence from the Introduction of Discretionary Thresholds*, AEJ: Economic Policy 9(2).
  - En República Checa, el amontonamiento bajo el umbral indica manipulación en cerca del 8,6 % de las compras bajo el límite.
  - Es la base del informe de amontonamiento (`cpi report-bunching`).
  - https://doi.org/10.1257/pol.20150511
- **Caires, Peralta y Mendes**, sobre Portugal.
  - Tras bajar los umbrales, la manipulación dominante fue dividir: el gasto por producto se mantiene y crece el número de contratos.
  - Es el patrón que mide `is_priority`.
- **Civio (España).**
  - Mismo comprador, mismo proveedor y mismo año sobre el umbral, con un subconjunto más fuerte de contratos el mismo día.
  - No publica precisión. Es la misma intuición: el mismo día es la señal fuerte.
- **Colombia (SECOP).**
  - Índices con pesos de expertos (regla ANOM-009 de fragmentación), pensados para ordenar casos y no como probabilidad.
  - Sin datos de verdad para validarlos.
- **Perú (RIMI, 2023).**
  - Umbral de 8 UIT más número de oferentes.
  - Sin validación.
- **DOZORRO (Ucrania).**
  - Modelo entrenado con unas 3.500 licitaciones etiquetadas por 20 expertos.
  - Los casos mejor puntuados se revisan y los indicadores se reponderan con ese resultado. Es el ciclo que se propone abajo.
- **Observatorio ChileCompra.**
  - Criterio: mismo código ONU, misma unidad, menos de 7 o 30 días y suma sobre el tope.
  - De 1.088 respuestas de organismos, 605 aceptaron la alerta, 176 la aceptaron en parte y 307 la rechazaron: cerca del 72 % la aceptó total o parcialmente.
  - Su informe sobre el Hospital Sótero del Río (junio 2025, ver oficio de Contraloría E48689/2025) describe cantidades modificadas después de elegir la cotización.

## Siguiente validación

1. **Tanda sin sesgo**, siguiendo el ciclo de DOZORRO.
   - Sortear 20 casos prioritarios y 20 no prioritarios con score ≥ 0,6, sin condicionar a solicitudes idénticas.
   - Revisarlos con el mismo protocolo. Eso da la precisión real de cada grupo.
   - Los anexos se bajan a ritmo humano: una orden por minuto, nunca en cola.
2. **Segundo revisor** sobre una parte de la muestra, para medir el acuerdo.
3. **Señal candidata: cantidades que suben después de cotizar.**
   - Comparar la cantidad de la orden con la cantidad pedida en la cotización. El caso del Sótero del Río y textos como "se cotiza por unidad… completar… 100 UTM" apuntan a esa señal.
   - Solo se puede medir donde hay cotizaciones (2025 en adelante).

## Resultado de la segunda muestra (03-11-2026)

`docs/validacion/muestra-revision-2.csv` y `docs/validacion/resultado-revision-2.md`. Sin el sesgo de la primera muestra:

| Grupo | Probable | Intervalo 95 % | Explicada | Indeterminada |
|---|---|---|---|---|
| Prioritarios (`is_priority`) | 18 de 20 (90 %) | 70 a 97 % | 1 | 1 |
| Score ≥ 0,6, no prioritarios | 15 de 20 (75 %) | 53 a 89 % | 3 | 2 |

- La prioridad ordena bien: los prioritarios aciertan más que el resto del corte por score. La diferencia de 15 puntos está dentro de intervalos que se traslapan, así que es una señal de orden, no una frontera.
- **Cómo se revisó.** Esta muestra se revisó **sin anexos**: Chrome dejó de iniciar descargas a mitad de la tanda 1 y el resto se decidió con la ficha de cada orden y el detalle de sus cotizaciones en la API. Los cuatro anexos que sí bajaron son certificados presupuestarios, uno por orden, y no cambian el veredicto. El revisor conocía el estrato de cada caso.
- **Cinco no prioritarios probables con órdenes idénticas bajo el 90 % del tope.** Tienen órdenes idénticas el mismo día, pero entre 64 y 89 UTM: La Florida con FRIMED, Universidad de Chile con J&J, Medtronic y Andrómaco, y Villarrica con TECNIKA. Sobre los 80 casos etiquetados de ambas muestras:

  | Corte para "en el tope" | Marcados | Probable entre marcados | Probable en el resto | Casos prioritarios v2 |
  |---|---|---|---|---|
  | 90 % (vigente) | 40 | 37 (93 %) | 28 de 40 (70 %) | 682 |
  | 75 % | 51 | 47 (92 %) | 18 de 29 (62 %) | 1.122 |

  Bajar el corte al 75 % mantiene la precisión y captura 10 casos probables más. **No se cambió**: el corte se elegiría con las mismas muestras que lo validan, y cambiarlo duplica la lista prioritaria. Si se adopta, hay que validarlo con una tanda nueva de casos marcados solo con el corte de 75 %, y separar la constante de la que usa la señal `cercania_al_tope` del score.
- Los 3 casos indeterminados (`FRAG-AD15AFCAEB85`, `FRAG-087FEC8DBEC1`, `FRAG-9E6FB742B522`) se revisaron en la lista de anexos del portal: solo hay cotizaciones de proveedores y certificados presupuestarios, que no dicen si la necesidad era una o varias. Quedan indeterminados; el portal no publica nada más que los resuelva.
- Confirmación (05 y 06-11-2026): la autora contrastó 10 casos (6 probables, 3 explicados y 1 indeterminado; 5 prioritarios y 5 no prioritarios) con las fichas del portal y confirmó los 10. Se corrigió o completó el motivo de cuatro (1, 5, 8 y 9), sin cambiar el veredicto. Los otros 30 siguen como propuesta (columna `revisor`).

## Clasificación automática (03-11-2026)

`uv run cpi classify` (también corre al final de `cpi detect`) escribe `data/detection/fragmentation_case_classes.parquet`. Ahí cada caso de la regla principal tiene un nivel, las señales que lo pusieron ahí (`signals`) y la versión de la clasificación (`classification_version`, hoy 1). El código está en `detection/classification.py`. Los niveles se evalúan en este orden:

1. **`explicacion_visible`**: la mitad o más de las órdenes nombran a un paciente ("paciente", "pcte" o "ficha"). Antes se borra "ficha técnica", que es la hoja de datos del producto.
2. **`patron_fuerte`**: se cumple al menos una de estas condiciones:
   - órdenes idénticas el mismo día, cada una en el tope (`is_priority`);
   - solicitudes idénticas publicadas el mismo día, cada una con presupuesto en el tope;
   - un texto de la orden o de la cotización que nombra el tope ("100 UTM").
3. **`patron_compatible`**: la misma compra repetida. Puede ser con órdenes idénticas el mismo día por cualquier monto, con órdenes idénticas en días distintos o con solicitudes idénticas cualquier día.
4. **`sin_evidencia_suficiente`**: no aparece ninguna de esas señales.

Las solicitudes solo existen donde se bajaron cotizaciones, así que `cpi classify` se vuelve a correr después de cada carga. Los niveles describen cuánto se parece un caso a una fragmentación; no la establecen.

Regla vigente, tope de 100 UTM:

| Nivel | Casos v2 | Casos v1 |
|---|---|---|
| Patrón fuerte | 916 | 5.257 |
| Patrón compatible | 1.650 | 8.497 |
| Explicación visible | 206 | 909 |
| Sin evidencia suficiente | 6.925 | 33.797 |

Contra los 80 casos revisados a mano de la regla principal (ambas muestras; detalle en `resultado-revision.md` y `resultado-revision-2.md`):

| Nivel | Casos | Probable | Explicada | Indeterminada |
|---|---|---|---|---|
| Patrón fuerte | 54 | 50 (93 %) | 2 | 2 |
| Patrón compatible | 11 | 8 (73 %) | 2 | 1 |
| Explicación visible | 2 | 0 | 2 | 0 |
| Sin evidencia suficiente | 13 | 7 | 4 | 2 |

- **El nivel fuerte es confiable.** Con la regla anterior el score no separaba; este nivel sí: 93 % de probables.
- **Lo que no ve:** 7 casos probables quedaron sin evidencia suficiente. Son compras repartidas entre productos distintos del mismo pedido (reactivos Roche para un mismo laboratorio) o repartidas en el tiempo sin órdenes idénticas. Las reglas ampliada y anual los cubren mejor, pero no priorizan.
- **Explicaciones que no detecta:** cirugías identificadas solo por pabellón, mudanzas a destinos distintos, medicamentos sin relación entre sí. Necesitan leer el texto con más contexto; ese es el uso previsto de Jev o de embeddings en la Fase 8.
- **No es una validación independiente.** La clasificación copia las señales que guiaron la revisión manual, que hizo el mismo revisor. Mide coherencia, no acierto. Hace falta una revisión humana de una muestra por nivel.
- La misma corrección de "ficha técnica" se aplicó a la lectura "explicación visible" del informe de casos: con solicitudes idénticas pasaron de 7 a 6 casos explicados y de 183 a 184 con agravantes.
