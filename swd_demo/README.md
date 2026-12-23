# SWD Test Data (`swd_demo`)

Datos de prueba ficticios cargados con la lógica real. No instalar en producción.

## Funcionalidad

- Piloto 19 Sandpiper Curve: 15 acuerdos, $680,502.90 / $593,102.90 / $87,400.00, factura elegible $73,900.
- 5 Thornfield Drive (40/40/20, anticipo, financiamiento pendiente), condominio Playa Serena, Unit 4B y tres estimados (enviado, aprobado y borrador).
- Usuarios de rol y de portal (contraseña de prueba swd2026).

## Requisitos

- Odoo 19 Community (sin módulos Enterprise).
- Traducción: `i18n/es_US.po` (Español EE. UU.).

## Pruebas

    python odoo-bin -c configs/swd.conf -d swd_dev -u swd_demo --test-enable --test-tags swd --stop-after-init
