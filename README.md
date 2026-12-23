# SWD
SF WINDOW AND DOOR SUPPLY CORP

Sistema de gestión de obras para Odoo 19 Community, organizado en dos módulos, **Proyectos** y **Estimados**: expediente por propiedad, contratos, órdenes de cambio,
hitos de pago, facturación, pagos con aplicación, costos y rentabilidad, obra (aperturas, permisos, punch list)
y portal privado del cliente (inglés / español EE. UU.).

| Módulo | Contenido |
|---|---|
| `swd_base` | Propiedades, expediente, roles, acceso al portal, cumplimiento |
| `swd_contract` | Estimados y su conversión, trabajo extra, contratos, versiones, órdenes de cambio, créditos, hitos, facturas, pagos |
| `swd_operations` | Aperturas, compras, costos, labor, rentabilidad, permisos, inspecciones |
| `swd_portal` | Portal del cliente |
| `swd_dashboard` | Consola de oficina |
| `swd_website` | Sitio web público y solicitudes de estimado |
| `swd_demo` | Datos de prueba ficticios (no instalar en producción) |

Arranque local: `python odoo-bin -c configs/swd.conf` → http://localhost:8075

Si el equipo no tiene impresoras configuradas y el arranque se queda esperando a CUPS, use `CUPS_SERVER=/tmp/no-cups.sock` delante del comando.

## Antes de usarlo con clientes reales
- Configurar el servidor de correo saliente: sin él, los estimados, contratos y avisos no salen.
- Revisar los datos de la empresa y agregar la calle y las licencias si se quieren mostrar.
- Sustituir los textos de las plantillas de contrato por los que revise su abogado.
- No instalar `swd_demo`: crea usuarios con contraseñas de prueba.

Documentación: `docs/ESTRUCTURA_PROYECTOS_ESTIMADOS.md`, `docs/PLAN_FEATURE_SWD.md`, `docs/AUDITORIA_REQUISITOS.md`.
