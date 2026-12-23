# Auditoría de requisitos — SWD (20-12-2026)

Fuente: `Tareas/Erick/Especificacion_Funcional_*.md`, ambos PDF y los mockups `1-client-portal.html` / `2-office-console.html`.
Evidencia: suite `--test-tags swd` (48 tests Python, 0 fallos, también con interfaz Enterprise) + revisión visual con navegador headless.

## Criterios de aceptación (sección 15)

| ID | Resultado | Evidencia |
|---|---|---|
| A01 Cliente con dos propiedades | ✅ | `test_a01_second_property_kept_apart` (Unit 4B separado del piloto) |
| A02 40/40/20 sobre $20,000 | ✅ | `test_a02_signing_40_40_20_freezes_version` |
| A03 Borrador +1,500 / aprobado +3,000 | ✅ | `test_a03_only_approved_changes_count_once` |
| A04 Crédito roofing | ✅ | `test_a04_credit_keeps_original_and_net`, `test_a04_roofing_credit` |
| A05 Pago combinado $95,488.57 | ✅ | `test_a05_combined_payment_single_income`, `test_a05_combined_wire` |
| A06 Anticipo antes de factura | ✅ | `test_a06_advance_not_counted_twice` |
| A07 Aplicar más de lo recibido | ✅ | `test_a07_cannot_apply_more_than_received` |
| A08 Factura $73,900, fence fuera | ✅ | `test_a08_eligible_invoice_and_fence_outside` (el asistente lo genera) |
| A09 Doble facturación del hito | ✅ | `test_a09_milestone_cannot_be_invoiced_twice` |
| A10 Pago devuelto | ✅ | `test_a10_returned_payment_stops_counting` |
| A11 Cifras del piloto | ✅ | `test_a11_pilot_totals` ($680,502.90 / $593,102.90 / $87,400.00) |
| A12 Factura no vencida | ✅ | Thornfield: $8,000 abierta con vencimiento 2027-01-17 (no vencida); Unit 4B vencida |
| A13 Recibo de $200 repartido | ✅ | `test_a13_shared_receipt_split_exactly` |
| A14 PO / factura proveedor / pago | ✅ | Compromiso = PO no facturado, costo = factura/recibo, caja = pagado (piloto) |
| A15 Tarifa congelada | ✅ | `test_a15_rate_change_keeps_history` |
| A16 Entrega parcial | ✅ | Piloto: 26/28 recibidas, backorder E01/E02 |
| A17 Medida revisada tras pedir | ✅ | `test_a17_revision_after_ordering_is_recorded` |
| A18 Acceso a otro cliente / archivo | ✅ | `test_a18_*`, `test_unpublished_file_is_not_served`, `test_portal_user_has_no_model_access` |
| A19 Versión sustituida | ✅ | `test_a19_superseded_version_cannot_be_signed`, smoke por HTTP |
| A20 Obra completa con saldo | ✅ | `test_a20_completed_work_keeps_financial_status` |
| A21 Financial summary | ✅ | Mismo cálculo (`_swd_financials`) en pantalla, portal y PDF; `test_reports_render_html` |
| A22 Empresas emisoras distintas | ⚠️ Parcial | Decisión: una compañía + contratista de registro. Campo `x_company_id` y reglas multiempresa existen; sin escenario multiempresa |
| A23 Permiso presentado ≠ aprobado | ✅ | `test_a23_submitted_permit_is_not_approved` |
| A24 Portal móvil | ✅ | CSS responsive; captura a 420 px revisada |

## Funcionalidad por sección

| Sección | Estado | Notas |
|---|---|---|
| 2–3 Estructura cliente → propiedad → proyecto → contratos | ✅ | |
| 4.1 Lead → proyecto sin duplicar contacto | ➖ | Retirado el 21-12-2026 por decisión del usuario: sin CRM, el expediente se crea desde el contacto o el estimado aceptado |
| 4.2 Medición/estimado por apertura, opciones | ✅ | Estimado = cotización; aperturas con historial |
| 4.3 Contrato, versiones, PDF, firma | ✅ | Firma en portal (dibujada) o registro de firma en papel con evidencia |
| 4.4 Hitos, días hábiles, estados derivados, excepciones con motivo | ✅ | |
| 4.5 Compras, entregas parciales, defectos | ✅ | Defecto como nota en apertura |
| 4.6 Permisos/HOA/ingeniería con revisiones | ✅ | |
| 4.7 Programación de cuadrillas | ⚠️ Parcial | Tareas de proyecto; sin planificador gráfico (Planning es Enterprise) |
| 4.8 Inspecciones, punch list, garantías | ✅ | Inspección = tipo de permiso; garantía = fechas del proyecto. Tickets de garantía = tareas del proyecto (sin modelo dedicado) |
| 5 Change orders, créditos, revisiones | ✅ | |
| 6 Facturas, pagos, saldos, alertas | ✅ | Recordatorios automáticos al cliente no activados (la spec pide revisión interna) |
| 7 Costos, labor, compromisos, rentabilidad | ✅ | Nómina formal fuera de alcance (spec) |
| 8 Portal | ✅ | Delegación de acceso hecha por la oficina, no por el propietario desde el portal |
| 10 Consola y reportes | ✅ | 10 reportes PDF; XLSX vía exportación estándar de listas. Waiver/Release pendiente de plantilla aprobada |
| 11 Integridad / auditoría | ✅ | Tracking en chatter + versiones; sin modelo de auditoría separado |
| 12 Roles y seguridad | ✅ | Instalador limitado a tareas asignadas por regla de registro |
| 13 Automatizaciones | ⚠️ Parcial | Firma → actividad a contabilidad; CO aprobada → tarea; publicar avance → aviso al cliente; cron de hitos por fecha |

## Pendientes conocidos

1. Test JS (Hoot) escrito pero omitido: falta `websocket-client` en el intérprete Python.
2. Waiver and Release: requiere plantilla aprobada por la empresa (la spec prohíbe inventarla).
3. Pagos en línea: el MVP muestra instrucciones de transferencia enmascaradas (permitido por la spec).

## Actualización 20-12-2026 (tarde)

- `swd_dev` con interfaz Enterprise (`web_enterprise`); `enterprise/addons` primero en `configs/swd.conf`, como en los demás clientes. Los módulos SWD siguen sin depender de Enterprise. Respaldo previo: `swd_dev_before_enterprise.dump` (scratchpad de la sesión).
- Nuevo expediente de prueba PRJ-0006 "1 Demo Lane" cuyo cliente es el Administrador: `/my/swd` con `admin` muestra el portal sin cambiar de usuario (test `test_admin_sees_own_showcase_in_portal`).
- Corregido durante la revisión visual: medio día de labor se cobraba como día completo; fecha mal formada en datos demo; etiquetas técnicas "X …" en asistentes y aplicaciones; título "Odoo" en diálogos; estado de permiso aprobado en el portal.
- Recorridos guiados para el cliente y la oficina: `Tareas/Erick/recorridos/*.html` (archivos autocontenidos).

## Actualización 21-12-2026

- Modo oscuro revisado con capturas reales. Backend: las reglas `[data-bs-theme="dark"]` nunca aplicaban en Odoo 19; ahora se usa el bundle `web.assets_web_dark`. Portal: sigue `prefers-color-scheme`. El contraste del acento está corregido.
- Apps reducidas a los procesos del negocio: Conversaciones, Contactos, Construcción, Facturación y Empleados. Detalle en `CHANGELOG.md`. Respaldo previo: `swd_dev_before_app_cleanup.dump` (scratchpad de la sesión).
- Requisito 4.1 (lead → expediente) retirado por decisión del usuario.
- CO-0030 de PRJ-0006, firmada a mano en el portal durante la revisión, vuelve a "Enviada para firma" para la demostración: se quitaron la evidencia de firma, la tarea de campo y los mensajes de aprobación.
- Tests: 48/48 pasan.
