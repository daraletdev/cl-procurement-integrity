# Compras ágiles de un mismo rubro en el año

Fuente de los datos: Dirección ChileCompra. Se reproduce con `uv run cpi detect` y `uv run cpi report-annual`.

> Los resultados son indicios estadísticos basados en patrones objetivos de datos públicos. No constituyen prueba de fraude, colusión ni una determinación legal. Cada caso requiere verificación documental independiente. Fuente de los datos: Dirección ChileCompra.

## 1. Resumen

La Directiva 35/2025 de ChileCompra, vigente desde el 22-12-2025, pide que el mecanismo de compra se decida sobre las necesidades del año: si lo que una entidad compra en un rubro durante el año supera las 100 UTM, corresponde licitar y no hacer varias compras ágiles.

- Medido por unidad de compra y clase de producto (código de 8 dígitos), 19.243 combinaciones de unidad y rubro pasan las 100 UTM en Compra Ágil desde que rige la directiva. Concentran el 50 % de lo comprado por Compra Ágil en ese período.
- La regla del proyecto se queda con la parte más estrecha del criterio: un mismo proveedor, al menos 3 órdenes en al menos 3 meses distintos. Marca 5.524 casos por 1.682.027 UTM.
- En 559 de ellos el 50 % o más de las órdenes tienen un total de al menos el 90 % del tope: compras recurrentes al mismo proveedor, ajustadas al tope de cada compra ágil. Es la lista priorizada.

Los datos llegan hasta el 09-10-2026: el año 2026 está incompleto y sus sumas solo pueden crecer. Son patrones compatibles con falta de planificación anual o con fragmentación, que requieren verificación documental.

## 2. Qué se mide

- Órdenes de tipo `AG` enviadas desde el 22-12-2025, no canceladas, agrupadas por año calendario.
- Cada orden aporta a cada rubro la parte de su total con impuestos que corresponde a sus líneas de ese rubro, en UTM del mes de envío. Una orden con productos de dos rubros cuenta en ambos, por su parte en cada uno.
- La directiva no dice a qué nivel se mide el rubro. La regla usa el más fino del catálogo de Mercado Público, la clase de producto, que es el que menos junta compras distintas.
- La directiva habla de la entidad y de cualquier proveedor; la regla exige unidad de compra y proveedor. Una necesidad repartida entre varios proveedores no queda en la regla, aunque sí en el criterio de la directiva (sección 3).

## 3. El criterio de la directiva, tal como está escrito

Unidad de compra, rubro y año, con cualquier proveedor, cuando la suma pasa el tope. Cuanto más amplio el rubro, más compras junta.

| Nivel del rubro | Combinaciones sobre el tope | De | Parte de lo comprado por Compra Ágil |
|---|---|---|---|
| rubro de primer nivel | 21.596 | 114.777 | 80 % |
| rubro de segundo nivel | 21.679 | 232.067 | 64 % |
| clase de producto (código de 8 dígitos) | 19.243 | 394.654 | 50 % |

Leído así, la mayor parte de lo comprado por Compra Ágil pasa el criterio de la directiva. Eso no es una lista de casos: incluye compras con licitación o convenio en curso, necesidades imprevisibles y gasto que la directiva no alcanzaba a ordenar en su primer año. Sirve para dimensionar, no para priorizar.

## 4. Casos de la regla por sector

| Sector | Casos | Priorizados | UTM de los casos | Comparten órdenes con la regla principal |
|---|---|---|---|---|
| Salud | 2.756 | 311 | 898.754 | 675 |
| Municipalidades | 1.415 | 104 | 315.210 | 209 |
| Gob. Central, Universidades | 752 | 89 | 318.330 | 226 |
| FFAA | 342 | 20 | 90.236 | 71 |
| Otros | 162 | 25 | 40.018 | 44 |
| Sin clasificar | 61 | 5 | 12.401 | 9 |
| Legislativo y judicial | 29 | 4 | 5.704 | 2 |
| Obras Públicas | 7 | 1 | 1.373 | 0 |

## 5. Lista priorizada

Casos con el 50 % o más de sus órdenes en el 90 % del tope o más, de mayor a menor suma. Se muestran 25 de 559. 165 de los 559 comparten alguna orden con un caso de la regla principal (mismo producto, 7 días); el resto son compras que esa regla no ve porque están separadas por semanas o meses.

| Caso | Organismo | Unidad | Proveedor | Rubro | Órdenes | Meses | Fechas | UTM | En el tope |
|---|---|---|---|---|---|---|---|---|---|
| ANUAL-A6C25C4FDDD8 | SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | Bienes y Servicios | ALCON LABORATORIOS CHILE LTDA | Equipamiento y suministros médicos / Productos quirúrgicos / Instrumentos de especialidad oftálmica y productos relacionados | 137 | 10 | 05-01 a 09-10 | 10.895 | 59 % |
| ANUAL-B8F130816591 | HOSPITAL PUERTO MONTT SERVICIO DE SALUD DEL RELONCAVI | Bienes y Servicios | Fresenius Kabi Chile Ltda. | Equipamiento y suministros médicos / Productos administrados por vía intravenosa y arterial / Bombas, analizadores, sensores y accesorios de infusión intravenosa | 52 | 10 | 09-01 a 06-10 | 4.798 | 85 % |
| ANUAL-1F6AFBB4C69D | HOSPITAL PUERTO MONTT SERVICIO DE SALUD DEL RELONCAVI | Bienes y Servicios | COMERCIAL MEDTRONIC CHILE LTDA | Equipamiento y suministros médicos / Productos para el cuidado de heridas / Cierres médicos de tejidos y productos relacionados | 60 | 10 | 15-01 a 08-10 | 4.629 | 60 % |
| ANUAL-4DD5633C7E28 | HOSPITAL DR GUSTAVO FRICKE DE VINA DEL MAR | Hospital Dr. Gustavo Fricke | COMERCIAL MEDTRONIC CHILE LTDA | Equipamiento y suministros médicos / Productos quirúrgicos / Instrumentos endoscópicos, suministros, accesorios y productos relacionados | 50 | 9 | 21-01 a 22-09 | 4.007 | 60 % |
| ANUAL-6FC57ED56B47 | HOSPITAL PUERTO MONTT SERVICIO DE SALUD DEL RELONCAVI | Fármacos | LABORATORIO BIOTOSCANA FARMA SPA | Medicamentos y productos farmacéuticos / Agentes antitumorales / Antimetabolitos | 40 | 9 | 19-01 a 14-09 | 3.676 | 75 % |
| ANUAL-24736B5BE571 | UNIVERSIDAD DE CHILE | Hospital Clínico Univ. de Chile - Insumos Clínicos | LIFEMED SOLUTIONS SPA | Equipamiento y suministros médicos / Productos administrados por vía intravenosa y arterial / Accesorios, catéteres y cánulas intravenosas y arteriales | 34 | 8 | 08-01 a 07-10 | 2.842 | 56 % |
| ANUAL-3ABA1F8CF0AD | UNIVERSIDAD DE CHILE | Hospital Clínico Univ. de Chile - Insumos Clínicos | COMERCIAL MEDTRONIC CHILE LTDA | Equipamiento y suministros médicos / Productos quirúrgicos / Instrumentos quirúrgicos de corte, trampas y productos relacionados | 38 | 9 | 07-01 a 05-10 | 2.618 | 61 % |
| ANUAL-559FC149425F | HOSPITAL BASE OSORNO | Bienes y Servicios | PINO Y CORDOVA SPA | Servicios profesionales, administrativos y consultorías de gestión empresarial / Servicios de recursos humanos / Servicios de personal temporal | 27 | 8 | 23-01 a 22-09 | 2.456 | 96 % |
| ANUAL-244DFE119E27 | SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | Fármacos | BIOMUNDO | Equipamiento y suministros médicos / Artículos médicos para urgencias y atención en terreno / Contenedores de almacenaje para servicios médicos de urgencia | 27 | 8 | 15-01 a 09-10 | 2.452 | 85 % |
| ANUAL-A3F6A6227730 | HOSPITAL PUERTO MONTT SERVICIO DE SALUD DEL RELONCAVI | Bienes y Servicios | COMERCIAL MEDTRONIC CHILE LTDA | Equipamiento y suministros médicos / Productos para imágenes y de medicina nuclear / Marcapasos cardiacos y productos relacionados | 26 | 7 | 26-01 a 07-08 | 2.265 | 69 % |
| ANUAL-F8596B273198 | UNIVERSIDAD DE CHILE | Hospital Clínico Univ. de Chile - Unidad de Medicamentos | Fresenius Kabi Chile Ltda. | Medicamentos y productos farmacéuticos / Medicamentos para el sistema nervioso central / Fármacos anestésicos, complementos relacionados y analépticos | 23 | 10 | 26-01 a 01-10 | 1.960 | 61 % |
| ANUAL-747B8C31D85E | UNIVERSIDAD DE CHILE | Hospital Clínico Univ. de Chile - Unidad de Medicamentos | CSL Behring SpA | Medicamentos y productos farmacéuticos / Medicamentos hematólicos / Medicamentos antianémicos | 19 | 5 | 30-04 a 07-09 | 1.872 | 100 % |
| ANUAL-F61B0517FA3F | HOSPITAL PUERTO MONTT SERVICIO DE SALUD DEL RELONCAVI | Bienes y Servicios | CicloMed | Equipamiento y suministros médicos / Productos administrados por vía intravenosa y arterial / Accesorios, catéteres y cánulas intravenosas y arteriales | 20 | 4 | 04-06 a 16-09 | 1.780 | 85 % |
| ANUAL-3E8E122A0A6D | FUERZA AEREA DE CHILE COMANDO LOGISTICO | Comando de Personal CEAFOSS | BAYER S A | Productos químicos industriales / Colorantes / Tinturas | 19 | 8 | 18-02 a 21-09 | 1.732 | 89 % |
| ANUAL-3FABFBDF5A19 | HOSPITAL PUERTO MONTT SERVICIO DE SALUD DEL RELONCAVI | Fármacos | NOVARTIS CHILE S A | Medicamentos y productos farmacéuticos / Agentes antitumorales / Antimetabolitos | 21 | 9 | 20-01 a 06-10 | 1.710 | 52 % |
| ANUAL-05941094085B | SERVICIO DE SALUD METROPOLITANA NORTE HOSPITAL SAN JOSE | Hospital San  José | IMPORTADORA MEGA MARKET SPA | Equipos y suministros de defensa, orden público, protección y seguridad / Seguridad y protección personal / Ropa protectora de seguridad contra materias peligrosas | 17 | 9 | 06-01 a 23-09 | 1.599 | 94 % |
| ANUAL-E249E8563948 | COMPLEJO ASISTENCIAL DR. SOTERO DEL RIO | COMPLEJO ASISTENCIAL DR. SOTERO DEL RIO | GRIFOLS CHILE S A | Equipamiento para laboratorios / Instrumentos de medida y experimentación / Reactivos de analizadores clínicos y diagnósticos | 18 | 5 | 26-06 a 08-10 | 1.457 | 50 % |
| ANUAL-A670C733C760 | UNIVERSIDAD DE CHILE | Hospital Clínico Univ. de Chile - Insumos Clínicos | POSITRONPHARMA S.A | Productos químicos industriales / Metales y gases / Metales de transición | 16 | 4 | 18-03 a 25-08 | 1.454 | 94 % |
| ANUAL-D93056FF82B0 | UNIVERSIDAD DE CHILE | Hospital Clínico Univ. de Chile - Unidad de Medicamentos | GUERBET CHILE LTDA.( EX MALLICKRODT CHILE LTDA) | Equipos y suministros de limpieza / Tratamiento, suministros y eliminación de agua y aguas residuales / Equipos para el tratamiento y suministro de agua | 15 | 6 | 22-01 a 05-10 | 1.443 | 100 % |
| ANUAL-8C052C9AC32B | SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | Bienes y Servicios | ALCON LABORATORIOS CHILE LTDA | Artículos de electrónica / Válvulas electrónicas / Válvulas electrónicas | 16 | 10 | 05-01 a 01-10 | 1.343 | 62 % |
| ANUAL-B10FD8AED649 | SERVICIO DE SALUD HOSPITAL DE RENGO | Unidad de Farmacia | DIA&TEC LTDA | Equipamiento para laboratorios / Instrumentos de medida y experimentación / Kits para ensayos manuales, controles de calidad, calibradores y normativas | 17 | 5 | 07-01 a 01-10 | 1.327 | 53 % |
| ANUAL-024B557BE73F | UNIVERSIDAD DE CHILE | Hospital Clínico Univ. de Chile - Insumos Clínicos | INDUSTRIAL Y COMERCIAL BAXTER DE CHILE LTDA | Equipamiento y suministros médicos / Productos para el cuidado de heridas / Agentes hemostáticos tópicos exógenos | 14 | 5 | 30-01 a 09-10 | 1.309 | 93 % |
| ANUAL-C749231802A4 | UNIVERSIDAD DE CHILE | Hospital Clínico Univ. de Chile - Unidad de Medicamentos | Fresenius Kabi Chile Ltda. | Medicamentos y productos farmacéuticos / Agentes que afectan el agua y los electrolitos / Electrolitos | 15 | 6 | 08-01 a 24-09 | 1.289 | 60 % |
| ANUAL-A54D49D611B2 | UNIVERSIDAD DE CHILE | Hospital Clínico Univ. de Chile - Unidad de Medicamentos | LABORATORIOS ANDROMACO S.A. | Medicamentos y productos farmacéuticos / Medicamentos hematólicos / Medicamentos antianémicos | 13 | 3 | 20-01 a 13-03 | 1.284 | 100 % |
| ANUAL-F6A5612FF408 | SERVICIO DE SALUD COQUIMBO HOSPITAL LA SERENA | Bienes y Servicios | SUR MEDICAL SPA | Equipamiento y suministros médicos / Productos quirúrgicos / Equipo endoscópico, accesorios y productos relacionados | 14 | 9 | 19-01 a 10-09 | 1.250 | 79 % |

Las órdenes de cada caso están en `data/detection/annual_fragmentation_case_orders.parquet`.

## 6. Qué revisar en cada caso

- Si la unidad tenía una licitación o un convenio del rubro en preparación o en curso, y las compras ágiles cubrían el período intermedio.
- Si la necesidad se podía estimar a comienzos de año. Las compras por paciente, las emergencias y los reemplazos imprevistos no se planifican igual que un consumo mensual.
- Si el producto tiene un solo proveedor posible (marcas exclusivas, repuestos originales). Licitar no cambiaría el proveedor, pero la vía sería trato directo fundado y no compras ágiles sucesivas.
- Si las órdenes del caso siguen un calendario regular (una por mes, por el mismo monto) o responden a pedidos distintos.

## 7. Límites

- El año en curso está incompleto. Un caso con pocas órdenes hoy puede crecer, y algunas combinaciones bajo el tope lo pasarán antes de diciembre.
- El rubro sale del catálogo de productos de cada línea, que llena el comprador. Un mismo bien puede estar catalogado en clases distintas, y una clase puede juntar bienes distintos.
- Exigir mismo proveedor y 3 meses deja fuera necesidades repartidas entre proveedores y compras concentradas en pocos meses.
- Los productos de proveedor único quedan en la lista: son de los primeros en aparecer porque se compran todos los meses al mismo proveedor.
- La directiva rige desde el 22-12-2025. Las compras anteriores no se evalúan con esta regla.
- Los nombres aparecen como los publica ChileCompra.
