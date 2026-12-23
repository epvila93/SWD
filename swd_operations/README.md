# SWD Operations (`swd_operations`)

Aperturas, compras y entregas, costos, labor semanal, rentabilidad, permisos, inspecciones y punch list.

## Funcionalidad

- Aperturas con medidas estimadas/verificadas e historial si cambian después de pedir.
- Órdenes de compra por fabricante desde aperturas aprobadas; entregas parciales y backorder.
- Gastos con reparto exacto entre proyectos/contratos; labor con tarifa congelada por línea.
- Rentabilidad: costo real, compromisos, costo final estimado, utilidad, margen y flujo de caja (interno).
- Permisos con revisiones y evidencia; inspecciones y punch list que bloquean solo su hito.
- Avance ponderado por especialidad, línea de tiempo publicable, documentos publicables y garantías.
- Reportes: rentabilidad, cierre y punch list, resumen de alcance, labor semanal.

## Requisitos

- Odoo 19 Community (sin módulos Enterprise).
- Traducción: `i18n/es_US.po` (Español EE. UU.).

## Pruebas

    python odoo-bin -c configs/swd.conf -d swd_dev -u swd_operations --test-enable --test-tags swd --stop-after-init
