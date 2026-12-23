# SWD Contracts & Billing (`swd_contract`)

Contratos, versiones, órdenes de cambio, créditos, hitos de pago, facturación y aplicación de pagos.

## Funcionalidad

- Contratos con líneas de alcance, opciones, plantillas (40/40/20, 30/15×4/10, 50/35/15, 30/40/30, 50/50, 100).
- Envío y firma: la versión aceptada queda congelada; cambios solo por orden de cambio o crédito.
- Órdenes de cambio con revisiones; una versión sustituida no se puede firmar.
- Créditos con original, ajuste y neto visibles una sola vez.
- Hitos con estado calculado (previsto, bloqueado, elegible, facturado, cobrado) y días hábiles.
- Asistente de facturación por hitos sin doble facturación; un pago se registra una vez y se reparte.
- Indicadores 6.1 por proyecto y reportes PDF: contrato, orden de cambio, solicitud de pago, recibo, estado de cuenta, resumen financiero.

## Requisitos

- Odoo 19 Community (sin módulos Enterprise).
- Traducción: `i18n/es_US.po` (Español EE. UU.).

## Pruebas

    python odoo-bin -c configs/swd.conf -d swd_dev -u swd_contract --test-enable --test-tags swd --stop-after-init
