# SWD Office Console (`swd_dashboard`)

Consola de oficina (OWL) y widget de barra de avance.

## Funcionalidad

- Indicadores consolidados, alertas internas y lista de proyectos activos.
- Acciones rápidas: nuevo cliente, expediente, estimado, orden de cambio, registrar pago, agregar producto.
- Widget `swd_pane_bar` para campos de porcentaje.

## Requisitos

- Odoo 19 Community (sin módulos Enterprise).
- Traducción: `i18n/es_US.po` (Español EE. UU.).

## Pruebas

    python odoo-bin -c configs/swd.conf -d swd_dev -u swd_dashboard --test-enable --test-tags swd --stop-after-init
