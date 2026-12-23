# Plan de mejoras SWD — revisión integral (diciembre 2026)

## 1. Objetivo

Revisar todo el desarrollo, corregir defectos, y acercar el sistema al proceso real de una empresa pequeña de suministro e instalación de ventanas y puertas de impacto en Florida. Todo debe verse atractivo y ser funcional. Se mantienen las reglas de la especificación: el sistema no inventa texto legal ni libera derechos de forma automática.

## 2. Proceso real investigado (Florida, residencial)

| Etapa | Práctica habitual | Regla o fuente |
|---|---|---|
| Visita y medición | Medición en sitio por apertura, sistema/NOA, presiones de diseño | Checklists municipales de ventanas y puertas |
| Contrato | Aviso de ley de gravámenes en contratos residenciales > $2,500 (1–4 unidades) | Fla. Stat. 713.015 |
| Contrato | Aviso del Fondo de Recuperación del Propietario (Homeowners' Construction Recovery Fund) | Fla. Stat. 489.1425 |
| Contrato | Venta firmada en el domicilio: derecho a cancelar hasta medianoche del 3.er día hábil; texto "BUYER'S RIGHT TO CANCEL" | Fla. Stat. 501.025 / 501.031 |
| Depósito | Si el cobro inicial supera el 10 % del contrato: solicitar permisos en 30 días y empezar la obra dentro de 90 días (salvo acuerdo escrito) | Fla. Stat. 489.126 |
| Permiso | Se presenta con la aprobación de producto (NOA / FL#) y, si aplica, la afiliación de HOA | Departamentos de construcción (North Port, Homestead, Miami Gardens) |
| Notice of Commencement | Obligatorio para mejoras > $5,000; se registra y vence si la obra no empieza en 90 días | Fla. Stat. 713.13 / 713.135, Miami-Dade y Broward |
| Fabricación | Plazos de 8–16 semanas, entregas parciales y backorders | Especificación (piloto: 26/28 unidades) |
| Instalación | Inspección en curso (buck / fijaciones según NOA) donde la exija el municipio; NOA en obra | Checklists de Tampa, Tamarac, Weston |
| Inspección final | Verificación de conformidad con la NOA, etiquetas y grabado del vidrio | Miami Lakes, Tampa |
| Cobro final | Declaración jurada del contratista (contractor's final payment affidavit) y releases de proveedores antes del pago final | Fla. Stat. 713.06 |
| Cierre | Garantías por producto e instalación, documentos finales | Especificación §4.8 |

Las cifras y plazos se configuran en Ajustes. Los textos legales vienen de las plantillas aprobadas por la empresa.

## 3. Mejoras propuestas

### 3.1 Cumplimiento de Florida (nuevo)
- Plantilla de términos: casillas que indican qué avisos legales incluye (ley de gravámenes, fondo de recuperación, derecho de cancelación). El texto lo pega la empresa.
- Contrato: indicador "Vendido en el domicilio del cliente". Calcula la fecha límite de cancelación (3 días hábiles desde la firma) y la muestra en el contrato, la consola y el portal.
- Contrato: aviso al enviar si el contrato residencial supera el umbral y la plantilla no declara el aviso legal correspondiente.
- Expediente: Notice of Commencement (requerido según umbral, fecha de registro, documento) y plazos de la regla del depósito del 10 % (fecha límite para solicitar el permiso y para empezar la obra).
- Hito final: requiere la declaración jurada final antes de facturarse. Se puede omitir con motivo registrado, igual que las demás excepciones.
- Consola: alertas de plazos legales próximos o vencidos.

### 3.2 Correcciones y pulido detectados en la revisión visual
- Estimados: lista propia (número, cliente, propiedad, expediente, vigencia, estado, total, contrato generado) en lugar de la lista genérica de Ventas.
- Aperturas: agrupadas por expediente; datos demo coherentes (las del expediente demo tienen orden de compra).

### 3.3 Hallazgos de las revisiones de código

**Portal (20 hallazgos; los accesos entre clientes son correctos).** Corregidos:
- Las rutas PDF solo sirven facturas y notas de crédito del cliente y recibos de cobros válidos. Antes servían facturas de proveedor y cheques rebotados.
- El historial de pagos ya no muestra pagos a proveedores.
- Para firmar hay que poder ver los importes. La firma se valida en el servidor: nombre, trazo dibujado, consentimiento electrónico y token de la versión vista.
- Avisos con códigos fijos: la URL ya no inyecta texto libre. Hay aviso también al firmar un contrato.
- Rechazar o pedir cambios exige un motivo.
- Archivos HTML/SVG publicados se descargan, no se abren dentro del portal. Se agrega `nosniff`.
- "Aún sin facturar" sale de los hitos. Las notas de crédito muestran saldo negativo.
- Contacto: redirección tras el envío y límite de longitud. Idioma con código exacto.
- Modales accesibles (rol de diálogo y foco). Botón de firma bloqueado tras el primer envío.

**Backend (25 hallazgos).** Se verifican uno por uno antes de corregir. Ver la sección 5.

### 3.4 Estándares
- Comentarios y docstrings en español (norma vigente desde el 21-12-2026).

## 4. Estado

| Fase | Estado |
|---|---|
| Investigación y revisión | Hecho |
| 3.1 Cumplimiento de Florida | Pendiente: requiere decisión de la empresa |
| 3.2 Pulido | Hecho |
| 3.3 Correcciones de revisión | Hecho |
| 3.4 Estándares | Hecho |
| Pruebas y capturas | Hecho |
| Simplificación, correos y accesos (22-12-2026) | Hecho, ver CHANGELOG v19.0.1.3 |
