# Plan FEATURE — SWD Construction Management (Odoo 19 Community)

> Proyecto personal (no aplica estándar Prointec). Prefijo de módulos `swd_`, todos los campos custom `x_`.
> Fuentes revisadas: `Erick/Especificacion_Funcional_*.md`, ambos PDF, `1-client-portal.html`, `2-office-console.html`.

## 1. Objetivo
Expediente central por propiedad/proyecto: estimado → contrato(s) → change orders/créditos → hitos →
facturas → pagos con asignación → costos/rentabilidad → obra (aperturas, permisos, punch list) → portal cliente
EN/ES. Solo módulos Community. Base nueva con datos de prueba que reproduzcan 19 Sandpiper Curve (A01–A24).

## 2. Análisis de normativas
Módulo nuevo — no aplica análisis previo. Repo `clients/SWD` vacío (solo README, rama `19.0`).

### Hallazgos de la revisión (decisiones tomadas)
| # | Hallazgo | Decisión |
|---|---|---|
| H1 | Spec: roofing es contrato dentro del proyecto 19. Mockup: roofing es proyecto aparte | Spec manda: 1 proyecto, 15 acuerdos. Mockup sirve de diseño |
| H2 | Roofing: mockup "pago con descuento" vs spec neto 41,500 / pagado 34,600 | Spec: crédito 4,500 como ajuste aprobado; cobro real 18,500 |
| H3 | Mockup marca otra empresa como contratista y SF como proveedor | Contratista de registro = partner por contrato; empresa Odoo = SF (pregunta abierta) |
| H4 | Contacto: mockup y spec dan nombres distintos | La demo usa nombres ficticios |
| H5 | Main contract 30/15/15/15/15/10 sobre 386,000 → hitos 1–5 pagados = 347,400 | Consistente; hito 6 (38,600) = retención, 15 días hábiles tras punch list + inspección |
| H6 | Wire oct. 95,488.57 = Main P5 57,900 + Soffits saldo 29,176.22 + Permit 8,412.35 | Un pago, 3 asignaciones (A05) |
| H7 | Sign/Documents/Planning son Enterprise | Firma vía `portal` signature (community); documentos = `ir.attachment` con flag de publicación |
| H8 | Mockup consola: markup CO tope 15%, tax 7%, compliance docs con vencimiento | Incluidos en settings + CO |

## 3. Dependencias (Community)
`base, mail, contacts, portal, sale_management, project, account, purchase, stock, hr, hr_expense,
hr_timesheet, l10n_us`. Sin `enterprise/` en `addons_path`.
CRM retirado el 21-12-2026 por decisión del usuario: el expediente nace del contacto o del estimado.

## 4. Modelos involucrados
| Modelo | Tipo | Propósito / campos principales |
|---|---|---|
| `swd.property` | Model | Dirección, unidad, tipo (casa/condo), asociación HOA, cliente, proyectos |
| `project.project` (inherit) | Model | Expediente: `x_code` PRJ-0001, `x_property_id`, `x_contract_ids`, KPIs 6.1 calculados |
| `swd.contract` | Model | CT-0001, tipo (main/additional/change), empresa emisora, contratista de registro, estado, versión vigente |
| `swd.contract.version` | Model | Snapshot congelado: líneas, términos, PDF, firmante, fecha, IP, estado (vigente/sustituida) |
| `swd.contract.line` | Model | Alcance: producto/servicio, UoM (EA/SF/LF/día/LS), qty, precio, costo interno, opcional/aceptada |
| `swd.change.order` | Model | CO-0001, contrato afectado, origen, costo directo, markup, días, fotos, crédito/ampliación, versiones |
| `swd.adjustment` | Model | Precio original / crédito / neto, razón, aprobación (roofing −4,500, tile −950) |
| `swd.milestone` | Model | % o monto, disparador, evidencia, fecha exigible (días hábiles), programado/facturado/pagado/restante, estado calculado |
| `swd.terms.template` | Model | Plantillas de scope, exclusiones, garantías, calendario (40/40/20, 30/15×4/10, 50/50…) |
| `account.move(.line)` (inherit) | Model | `x_project_id`, `x_contract_id`, `x_milestone_id`; bloqueo de doble facturación |
| `swd.payment.allocation` | Model | Pago → contrato/hito/factura, monto, reversión con motivo; saldo sin aplicar |
| `swd.invoice.wizard` | TransientModel | Seleccionar hitos elegibles de varios contratos → 1 factura |
| `swd.opening` | Model | W01/D03, ubicación, tipo, medidas est./verif., sistema, vidrio, NOA/FBC, estado, historial |
| `swd.cost.entry` (+ `.allocation`) | Model | Gasto por categoría, reparto que suma exacto (A13) |
| `swd.labor.line` | Model | Persona, fecha, proyecto, días/horas, tarifa congelada, bono (A15) |
| `swd.permit` (incluye inspecciones) / `swd.punch.item` | Model | Requisitos, revisiones, resultado, evidencia, bloqueo de hitos |
| `swd.project.update` | Model | Timeline publicado al portal (texto, fotos, fecha, autor) |
| `swd.portal.access` | Model | Contacto ↔ proyecto, permisos (ver finanzas, firmar), revocación |
| `swd.compliance.doc` | Model | Seguros/licencias con vencimiento (alerta en dashboard) |

## 5. Fases incrementales (cada una instalable)
Sub-planes detallados en `docs/subplans/` se escriben al aprobar cada fase.

**Fase 0 — Entorno y base de datos**
- `configs/swd.conf` (community-only: `odoo/odoo/addons,odoo/addons,clients/SWD`, puerto 8075).
- BD `swd_dev` nueva, sin demo Odoo, idiomas `en_US` + `es_419`, compañía SF, USD, `l10n_us`, TZ America/New_York.
- Resultado: Odoo arranca sin enterprise; módulos base instalados.

**Fase 1 — `swd_base`**: grupos (dueño, ventas/admin, contabilidad, compras, gerente obra, instalador),
`swd.property`, extensión de proyecto, secuencias, settings (markup, tax, marca, compliance), menús.
Resultado: clientes, propiedades y expedientes (A01).

**Fase 2 — `swd_contract`**: contratos, versiones, líneas, plantillas, change orders, ajustes, hitos;
estimado = `sale.order` (líneas por apertura, opcionales) → "Crear contrato". Reportes PDF Contract / Change Order.
Resultado: A02, A03, A04, A19.

**Fase 3 — `swd_billing`**: wizard de facturación por hitos, bloqueo doble factura, asignación de pagos,
anticipos, reversos, KPIs 6.1, Payment Request / Receipt / Statement / Financial Summary (PDF + XLSX).
Resultado: A05–A12, A21, A22.

**Fase 4 — `swd_portal`**: `/my/swd/...` con diseño del mockup (rail lateral, KPIs, ledger por acuerdo,
barras "pane", contrato, COs con firma, pagos, programa de ventanas, avance, documentos, contacto),
EN/ES, móvil, reglas de registro + checks en controlador para adjuntos. Resultado: A18, A24.

**Fase 5 — `swd_dashboard`** (OWL): consola de oficina (KPIs, banners de COs sin firmar y compliance vencido,
proyectos), widgets en formulario: ledger por acuerdo, barra pane, resumen de hitos.

**Fase 6 — `swd_operations`**: aperturas + revisiones, compras/entregas parciales por apertura, costos con
reparto, labor semanal, rentabilidad (costo real/comprometido/final, margen, cash flow). A13–A17.

**Fase 7 — `swd_field`**: permisos/HOA/ingeniería con revisiones, inspecciones, punch list que bloquea hitos,
avance por especialidad con pesos, garantías, cierre multidimensional. A20, A23.

**Fase 8 — `swd_demo`**: datos de prueba vía `post_init_hook` (ORM, facturas y pagos contabilizados):
19 Sandpiper (15 acuerdos, $680,502.90 / $593,102.90 / $87,400.00; invoice $73,900 generable con wizard),
5 Thurston Drive, condo Playa del Sol, Ocean Ridge (cotización), usuarios portal y de rol. A11.

### Decisiones confirmadas (20-12-2026)
- Compañía Odoo: **SF Window and Door Supply Corp.** (única). La empresa contratista = partner "contratista de registro" por contrato.
- Ejecución: todas las fases seguidas, deteniéndose solo ante errores o riesgos.
- Ajuste de empaquetado: facturación/pagos (Fase 3) vive dentro de `swd_contract` (núcleo financiero) y obra (Fase 7)
  dentro de `swd_operations`, para evitar overrides cruzados de cálculos. Módulos finales:
  `swd_base`, `swd_contract`, `swd_operations`, `swd_portal`, `swd_dashboard`, `swd_demo`.
- Prefijo `x_` en todos los campos custom, excepto `active` (requerido por el mecanismo de archivado de Odoo).
- (20-12-2026, ajuste del usuario) Se aplican los estándares de código Prointec (PROINTEC_RULES, CLEAN_CODE,
  ORG_STANDARDS) y los personales, **excepto** los que representan a la organización: autor en manifest
  (SF Window and Door Supply Corp.), nombre de módulos (`swd_`) y nombre de campos (`x_`, también en modelos heredados).
- (20-12-2026) Idioma por defecto: **inglés** (empresa de EE. UU.). Traducción: **español de Estados Unidos** (`es_US`, con `es.po` de respaldo) en lugar de `es_CR`.

## 6. Estado
- [x] Fase 0 — BD `swd_dev` (Community, plan contable US, idiomas en_US + es_US), conf `configs/swd.conf` puerto 8075
- [x] Fases 1–8 — instaladas y probadas (46 tests `swd`, 0 fallos). Ver `docs/AUDITORIA_REQUISITOS.md`

## 7. Riesgos / avisos
- Alcance grande (~8 módulos). Se ejecuta fase por fase con confirmación.
- `x_` en campos definidos en código: válido en Odoo, pero no se deben crear campos manuales (Studio) con el mismo nombre.
- Contabilidad US real (impuestos, depósitos, retenciones) queda como configuración de prueba; validar con contador.

## Checklist de entrega

- [ ] ir.model.access.csv actualizado para todos los modelos nuevos
- [ ] Grupos de seguridad definidos si aplica
- [ ] Archivo .po actualizado con todas las cadenas nuevas
- [ ] __manifest__.py: versión bump y dependencias actualizadas
- [ ] Vistas incluidas en `data` del manifest
- [ ] No quedan strings sin `_()` en código Python visible al usuario
- [ ] Código en inglés; README/CHANGELOG en español
- [ ] Funciones ≤ 20 líneas, ≤ 4 parámetros, complejidad ≤ 10, anidamiento ≤ 3
- [ ] Comentarios y docstrings en inglés, explican el WHY
- [ ] Prefijo de campos: x_ (todos los campos custom, por decisión del proyecto)
- [ ] _logger en lugar de print(); UserError/ValidationError, nunca Exception bare
- [ ] index.html generado con /generate-module-index (opcional en proyecto personal)

## Registro de eficiencia

| Fase | Inicio | Fin | Archivos | Incidencias | Notas |
|---|---|---|---|---|---|
| 0–8 | 20-12-2026 | 20-12-2026 | 6 módulos | `target=inline` inválido en v19; `%%` en QWeb; `calc()`/`min()` en libsass; wkhtmltopdf lento sin HTTP; idioma frontend por cookie; moneda vacía en proyectos sin compañía | Todas corregidas |
