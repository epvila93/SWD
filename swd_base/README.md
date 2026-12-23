# SWD Base (`swd_base`)

Propiedades, expediente de obra, roles, acceso al portal y configuración de la empresa.

## Funcionalidad

- Propiedad (dirección, unidad, tipo, asociación/HOA) con varios proyectos en el tiempo.
- Proyecto como expediente central (código PRJ-0001, estados físico y documental independientes).
- Roles: dueño/gerente, ventas/administración, contabilidad, compras, gerente de obra, instalador.
- Acceso al portal por proyecto y contacto (ver finanzas, firmar, revocación).
- Documentos de cumplimiento (seguros, licencias) con alerta de vencimiento.
- Idioma Español (EE. UU.) `es_US`.
- Grupo "Show standard Odoo apps": oculta Ventas, Compras, Inventario y Proyecto para quien no lo tenga.

## Requisitos

- Odoo 19 Community (sin módulos Enterprise).
- Traducción: `i18n/es_US.po` (Español EE. UU.).

## Pruebas

    python odoo-bin -c configs/swd.conf -d swd_dev -u swd_base --test-enable --test-tags swd --stop-after-init
