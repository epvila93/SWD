# SWD Client Portal (`swd_portal`)

Portal privado del cliente con el diseño aprobado en los mockups.

## Funcionalidad

- Mis proyectos, resumen con indicadores, saldo independiente por acuerdo.
- Contratos y órdenes de cambio con firma dibujada; aceptar, rechazar o pedir revisión.
- Pagos, facturas, recibos, estado de cuenta y resumen financiero en PDF.
- Programa de ventanas y puertas, avance, permisos, inspecciones y documentos publicados.
- Autorización en servidor para cada registro y archivo; inglés / español; móvil.

## Requisitos

- Odoo 19 Community (sin módulos Enterprise).
- Traducción: `i18n/es_US.po` (Español EE. UU.).

## Pruebas

    python odoo-bin -c configs/swd.conf -d swd_dev -u swd_portal --test-enable --test-tags swd --stop-after-init
