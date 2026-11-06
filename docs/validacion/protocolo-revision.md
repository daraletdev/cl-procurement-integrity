# Protocolo de revisión manual de casos

Fecha: 14-10-2026.

> Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.

La revisión mide qué parte de los casos de cada lista resulta, después de leer los documentos de la compra, una fragmentación probable. Es lo único que da una cifra de confianza propia del proyecto: las reglas solo dicen qué casos se parecen a una fragmentación.

## La muestra

`docs/validacion/muestra-revision.csv`, generada con `uv run cpi review-sample` (semilla fija: siempre sale la misma). Tiene 10 casos por estrato, todos del tope de 100 UTM (desde el 12-12-2024):

| Estrato | De dónde sale |
|---|---|
| `agravantes` | Solicitudes idénticas el mismo día, con agravantes (texto que nombra el tope, el mismo producto comprado por licitación o convenio, o suma sobre 1.000 UTM) |
| `sin_explicacion` | Solicitudes idénticas el mismo día, sin agravantes ni explicación visible |
| `un_oferente` | Un solo oferente y presupuestos en el tope, sin solicitudes idénticas |
| `ampliada` | Solo en la regla ampliada: mismo proveedor, productos distintos |
| `control` | Casos de la regla principal con score bajo 0,6 |

La columna `tanda` divide la muestra: la **tanda 1** son los primeros 4 casos de cada estrato (20 en total) y se revisa primero; alcanza para comparar estratos. La tanda 2 son los 6 restantes de cada estrato y angosta los intervalos.

Dentro de cada tanda, las filas están en orden aleatorio y las columnas `estrato` y `score` van al final. **Ocúltalas antes de revisar**: saber de qué lista viene un caso sesga el veredicto.

El comando no sobrescribe una muestra existente, para no perder etiquetas.

## Qué revisar en cada caso

1. Abrir cada orden desde la columna `enlaces` y leer la ficha: nombre, ítems, cantidades, montos, fechas y notas.
2. En la ficha, abrir **Ver Anexos**: resolución de compra, cotizaciones adjuntas, fundamento o memorándum del requerimiento. Esa página pide un reCAPTCHA y la API responde 403 a los archivos, así que los anexos solo se abren a mano; no se automatiza. El expediente del caso (`uv run cpi dossier --case ID`) lista los nombres de los documentos que la API asocia a cada cotización, para saber qué buscar.
3. Si la orden nombra su cotización (`...-COTYY`), abrirla en `https://buscador.mercadopublico.cl/ficha?code=<código>`: descripción, productos solicitados, presupuesto, dirección y plazo de entrega, ofertas.
4. Comparar las órdenes del caso entre sí: ¿responden a una misma necesidad conocida de antemano o a necesidades distintas?

## Veredicto

Una de tres, en la columna `veredicto`:

- **`probable`**: las órdenes cubren una misma necesidad que ya se conocía al momento de la primera (mismo objeto y destino, publicadas juntas, un documento que muestra la cantidad total, el mismo requerimiento interno) y ningún documento justifica tramitarlas por separado.
- **`explicada`**: un documento acredita una razón para comprar por separado: compra por paciente o por pabellón identificada, destinos o servicios distintos, entregas parciales previstas, programación por etapas fundada o contingencia acreditada. También si los productos no tienen relación entre sí.
- **`indeterminada`**: los documentos públicos no alcanzan para decidir (anexos vacíos o ilegibles, sin fundamento publicado).

En `motivo`, una frase con la evidencia ("misma resolución para las 4 órdenes", "cada orden indica un paciente distinto", "sin anexos"). En `documentos_revisados`, qué se abrió. Completar `revisor` y `fecha_revision`.

`probable` no significa infracción: la intención de variar el procedimiento solo la puede establecer quien investiga. Significa que los documentos públicos no muestran una razón para haber dividido la compra.

## Resultado

`uv run cpi review-score` escribe `docs/validacion/resultado-revision.md`: por estrato, cuántos casos se revisaron, cuántos de cada veredicto y la parte `probable` con su intervalo de 95 % (Wilson). Se puede correr a medida que avanza la revisión.

Cómo leerlo:

- La parte `probable` de cada estrato es la precisión de esa lista.
- El control dice cuánto aparece `probable` cuando la regla es débil. Si es parecido al de las listas, las listas no están agregando información.
- Con 4 casos por estrato (tanda 1) el intervalo es muy ancho (con 3 de 4, va de 30 % a 95 %); con 10, sigue siendo ancho (con 7 de 10, va de 40 % a 89 %). Para afinar un estrato, ampliar la muestra con `--size` en un archivo nuevo.

## Segunda muestra (03-11-2026)

`docs/validacion/muestra-revision-2.csv`, generada con `uv run cpi review-sample --design prioridad`. Mide la precisión de la priorización (`docs/validacion/priorizacion.md`) sin el sesgo de la primera muestra:

| Estrato | De dónde sale |
|---|---|
| `prioritario` | Casos con `is_priority` (órdenes idénticas el mismo día, cada una en el tope), con cualquier score |
| `no_prioritario` | Casos con score de 0,6 o más que no son prioritarios |

20 casos por estrato, sorteados al azar dentro de cada grupo (semilla `2026-11-03`), sin exigir cotizaciones y sin repetir casos de la primera muestra. La tanda 1 son 10 por estrato. El protocolo y los veredictos son los mismos. El resultado se escribe con `uv run cpi review-score --sample docs/validacion/muestra-revision-2.csv --output docs/validacion/resultado-revision-2.md`.
