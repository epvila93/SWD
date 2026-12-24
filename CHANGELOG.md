# Changelog

## 24-12-2026 (v19.0.2.10) — Medidas, recordatorios y español al actualizar

- La medida de cada apertura se completa con el ancho y el alto; antes salía vacía en listas, portal y pedidos si no se escribía aparte. Las aperturas existentes se completan al actualizar.
- Reenviar un estimado sustituye el recordatorio de llamada; antes se acumulaban.
- Al actualizar una base ya instalada se recargan los textos en español. Antes quedaban nombres anteriores, como "Informes" en el menú Dinero.
- La lista de materiales del proyecto deja el color en la etiqueta de estado, como las demás.

## 24-12-2026 (v19.0.2.9) — Vistas, búsquedas y menús

- Tarjetas (kanban) en proyectos, estimados, contratos, órdenes de cambio, pagos previstos, aberturas, permisos, pendientes finales, avances, documentos, compras, facturas, gastos, notas, propiedades, galería y solicitudes web. Proyectos y pendientes finales cambian de estado arrastrando la tarjeta.
- Calendarios de proyectos, vencimientos, facturas, entregas, permisos, pendientes finales, avances y cuadrilla. Facturas y vencimientos son de solo lectura.
- Vistas de actividades, gráficos y tablas dinámicas donde ayudan a decidir.
- Búsquedas con filtros de trabajo ("Vencidas", "Por pedir", "Sin recibo", "Fuera de plazo"…), fechas y agrupaciones. Panel lateral en aberturas y documentos.
- Listas: lo esencial siempre visible y lo demás como columna opcional. El color queda en la etiqueta de estado, no en la fila entera.
- Formularios: grupos con título, medidas en una línea (ancho × alto), cintas de estado y botones que dicen la acción. Pestañas del proyecto en el orden del trabajo.
- Menú: Consola, Proyectos, Estimados, Obra, Dinero y Configuración. Desaparece "Reports", que mezclaba informes con listas de trabajo.
- Se quitan tres campos calculados sin uso (no guardaban datos) y la vista suelta de avance por oficio, que no tenía menú.

## 24-12-2026 (v19.0.2.8) — Los enlaces de los correos abren siempre el portal

- Los botones de los correos al cliente abren el portal con cualquier sesión. Si los abre alguien de la oficina, ve el portal como lo ve el cliente, con un aviso y un enlace al expediente.
- Esa vista previa es solo para mirar: no firma, no deja notas y no cambia preferencias. Los importes se muestran solo a ventas, contabilidad y gerencia.
- Los avisos genéricos de Odoo sobre una factura de obra abren los pagos del proyecto en nuestro portal, no la página genérica de facturas.
- Quien abre un enlace con otro usuario lee qué pasa y puede entrar con el correcto.
- Corregido: la dirección de la empresa se cortaba en el teléfono (página Contacto).

## 23-12-2026 (v19.0.2.7) — Correos, enlaces y documentos PDF

- Corregido: "Abrir estimado" desde el correo daba "página no encontrada" si el estimado seguía en borrador, se había reabierto para cambiar precios o estaba perdido. Ahora el cliente lee qué pasa y con quién hablar; la oficina ve una vista previa.
- Cualquier correo que lleve el enlace deja el estimado como enviado, también con "Enviar más tarde".
- La oficina que abre el enlace del cliente desde su copia del correo llega a la ficha del proyecto.
- Todos los correos comparten un diseño con el logo, los datos de la empresa y un resumen del documento. Ya no llevan el botón genérico ni la firma de Odoo.
- Correos nuevos: factura, recibo de pago (botón "Enviar recibo por correo"), avance de obra, invitación al portal y aviso de solicitud del sitio web.
- El primer documento que se envía a un contacto autorizado también crea su acceso al portal, para que el enlace le sirva.
- Los PDF se rediseñaron: membrete, franja de título, tablas limpias, títulos que no quedan solos al final de la página, firmas juntas y pie con número de página.
- Cada documento sale completo en el idioma del cliente; antes mezclaba inglés y español.
- Al actualizar, las plantillas de correo de SWD vuelven a su texto original una sola vez. Si se habían cambiado a mano, hay que repetir el cambio.

## 23-12-2026 (v19.0.2.5) — Sitio web y marca de la empresa

- Nuevo módulo `swd_website`: el sitio sfwindowdoors.com dentro de Odoo, con las mismas direcciones, más pasos del proyecto, preguntas frecuentes, botones fijos en el teléfono y datos para buscadores.
- Quien pide un estimado en la web llega a la consola ("Solicitudes del sitio web por responder"). Un botón crea el cliente e inicia el estimado.
- Portal, acceso, estimado, correos, documentos y consola usan los colores, la letra y el emblema del sitio, en claro y oscuro.
- Inglés por defecto en todo; español solo cuando la persona lo elige. Los clientes nuevos se crean en inglés.

## 23-12-2026 (v19.0.2.4) — Instalación mínima para Odoo.sh

- Funciona con 49 módulos: los SWD, lo que necesitan, la interfaz Enterprise y la verificación en dos pasos.
- Corregidos dos fallos que solo aparecían sin los módulos extra de Enterprise: el rol de compras no abría facturas y la instalación chocaba si el idioma ya existía.
- Corregido: facturar hitos y registrar pagos desde la pantalla daba "falta el hito". Ahora hay una prueba que usa el diálogo como el navegador.
- Corregido: "Saldo completo" en el pago ahora es un interruptor; el botón pedía guardar primero.
- Corregido: al registrar un pago, su factura queda pagada. Antes solo se pagaba el hito y el cliente la seguía viendo abierta. Un cheque devuelto o una reversión la vuelve a abrir.

## 23-12-2026 (v19.0.2.3) — Imagen del portal y de la consola

- El color de la empresa (Configuración → Color de acento) manda en botones, avances, menú y cabeceras del portal; antes era un azul genérico.
- La cabecera del proyecto muestra las ventanas y puertas del cliente a escala: vidrio lleno si están instaladas, contorno si faltan.
- El cliente que entra a `/my` llega a sus proyectos y no a la página general de Odoo.
- Estimado, galería, acceso y consola de oficina comparten la misma imagen, en claro, oscuro y móvil.

## 23-12-2026 (v19.0.2.2) — Galería, reseñas y privacidad del estimado

- El estimado sale del correo de la empresa (Configuración → Correo de estimados; si está vacío, el correo general).
- Letra pequeña fija en la página, el PDF y el correo. Está en la plantilla, no en un campo: en la página y el PDF la oficina no la puede borrar.
- Al firmarse el contrato (o aprobarse la orden de cambio) el enlace del estimado deja de mostrar el documento y pide iniciar sesión.
- Galería de proyectos realizados (Proyectos → Proyectos realizados): título, ciudad, año, texto y fotos. Se publica solo con fotos y con el permiso del dueño. Se puede apagar en cada estimado.
- Reseñas: las escribe el cliente en su portal cuando la obra está prácticamente terminada; se muestran solo si él lo acepta. La oficina no puede escribirlas ni cambiarlas.
- Pendiente para más adelante: enlazar redes sociales y reseñas de la página web.

## 23-12-2026 (v19.0.2.1) — Notas del cliente en el portal

- El cliente deja notas sobre el proyecto, un contrato, una orden de cambio, una ventana o puerta, o una factura. Solo sobre lo que ya puede ver.
- La oficina las recibe en la consola ("Notas de clientes por responder"), en Proyectos → Notas de clientes y en el botón del proyecto. La respuesta aparece en el portal junto a la nota y, si el cliente pidió correos, también se le envía.
- Las notas van aparte del historial interno: el cliente nunca lee mensajes internos. La oficina no puede modificar lo que escribió el cliente ni una respuesta ya enviada.
- Obra responde las notas de obra; las de contratos, cambios y facturas son de ventas y contabilidad.
- Los mensajes de la página Contacto quedan en el mismo lugar, con su respuesta.
- La demo usa cifras, cotizaciones y costos inventados.


## 22-12-2026 (v19.0.2.0) — Proyectos y Estimados

Reestructuración según el documento "Estructura de Proyectos y Estimados". La correspondencia punto por punto está en `docs/ESTRUCTURA_PROYECTOS_ESTIMADOS.md`.

### Menú
- Dos módulos principales: **Proyectos** (la consola es su portada) y **Estimados**. Informes y Configuración quedan aparte, según el rol.

### Estimados
- Funcionan sin proyecto: borrador → enviado → aprobado → convertido, o no aprobado. Numeración propia (EST-0001).
- La dirección de la obra se escribe en una línea; las partidas no necesitan un producto del catálogo.
- "Enviar al cliente" abre el correo ya redactado con el PDF. A los tres días hay un recordatorio de seguimiento.
- Al aprobarse se convierte en un proyecto nuevo, en un contrato adicional o en una orden de cambio. Se copian líneas, precios, honorario y notas; si los totales no coinciden, la conversión se detiene.
- El cliente abre el estimado desde el correo, sin usuario, en una página con la imagen de la empresa: lo aprueba con su nombre o envía una pregunta. Se aprueba el precio que está en pantalla.
- Aprobar un estimado ya no crea entregas ni tareas.

### Proyecto
- Resumen financiero arriba: contratado, facturado, cobrado, gastado, por cobrar y ganancia esperada. Gastado y ganancia solo los ve contabilidad y gerencia.
- Pestañas: Resumen, Contratos y cambios, Materiales, Facturas y pagos, Gastos, Permisos y avance, Documentos y fotos, Detalles.
- Desde el proyecto se crean estimados, contratos, órdenes de cambio, trabajo extra y gastos.

### Precios y cobro
- Honorario del contratista (%) sobre las líneas con precio, visible para el cliente. Una línea puede quedar sin honorario (por ejemplo, un permiso al costo).
- Tope de honorario por contrato: una orden de cambio que lo supere muestra un aviso.
- **Trabajo extra:** un formulario registra lo ya aprobado por el cliente (correo, teléfono o papel), con créditos, y deja la factura en borrador.
- Las facturas vencen en días hábiles y detallan las partidas cuando cobran el acuerdo completo.

### Roles
- Ventas, contabilidad, obra y compras no podían abrir un proyecto: un campo sin permiso bloqueaba la pantalla. Corregido, con una prueba que abre cada formulario con cada rol.
- Los importes del proyecto solo los leen ventas, contabilidad y gerencia, también por conexión externa.
- Contabilidad y compras ven permisos, pendientes y avance en solo lectura.

### Pantallas
- En proyecto, contrato y orden de cambio el historial va debajo cuando la pantalla no da para las dos columnas; antes se cortaban las pestañas.

### Actualización
- `migrations/19.0.2.0.20261222` adapta las bases existentes. Los estimados anteriores conservan su número.

## 22-12-2026 (v19.0.1.4) — Rediseño visual del portal y de la consola

Sin dependencias nuevas ni cambios en cálculos, firmas o permisos.

### Portal del cliente
- **Una sola cuenta:** el total y sus partes (pagado, facturado, por facturar) en un panel con barra y leyenda. Sustituye a las tarjetas que repetían el mismo saldo.
- **Ventanas y puertas a escala:** cada pieza se dibuja con sus medidas y su configuración (`swd.opening._swd_drawing`). En color, las instaladas; en gris, las entregadas; en línea punteada, las pendientes. Filtro por estado para el dibujo y la lista. Sin medidas no se dibuja nada.
- **Avance:** lo abierto lleva barra; lo terminado pasa a una lista aparte. La línea de tiempo se completa al desplazarse.
- Avisos con icono y fondo en lugar de franjas laterales. Iconos SVG en lugar de letras y flechas de texto.
- Teléfono: el menú ocupa su propia fila y muestra la página actual.
- Accesibilidad: al cerrar una ventana con Escape o tocando fuera, el foco vuelve al botón que la abrió; Tab no sale de la ventana abierta.
- Movimiento breve en botones y ventanas, desactivado con "reducir movimiento".

### Consola de oficina
- Lo contratado y sus partes en un solo panel; lo vencido en rojo junto a las facturas abiertas.
- "Requiere atención" marca lo urgente con texto y color, no solo con color.

### Pruebas y demo
- Pruebas de la geometría del dibujo y de que las ocho páginas del portal abren con y sin datos.
- Demo: se quitan los textos "26 de 28 unidades", que no coincidían con el listado de piezas.

## 22-12-2026 (v19.0.1.3) — Gestión más simple, correos al cliente y revisión de accesos

### Menos datos que llenar
- Formularios cortos: **Nuevo cliente**, **Nuevo proyecto** (crea propiedad, proyecto, contrato en borrador con su calendario y acceso al portal), **Nueva orden de cambio** (propone el contrato principal firmado) y **Agregar producto**.
- Catálogo de productos: al elegir un sistema se llenan modelo, fabricante, aprobación, costo y precio.
- Proyecto: de 12 indicadores a 4 o 5, y de 11 pestañas a 7. Los reportes quedan en el menú Imprimir.
- Contrato y orden de cambio: lo poco usado pasa a "Otros detalles" o a columnas opcionales.
- Menús sin duplicados; los hitos y las aplicaciones de pago pasan a Informes. "Expediente" ahora se llama "Proyecto".

### Modelos eliminados
- `swd.inspection`: la inspección es un tipo de `swd.permit`, con el mismo flujo y el mismo bloqueo de hitos.
- `swd.permit.revision` y `swd.opening.revision`: las respuestas y los cambios de medida quedan fechados en el historial del registro.
- `swd.warranty`: la garantía son tres datos del proyecto (inicio, años de producto y años de mano de obra), visibles en el portal.
- También se quitan campos que nadie usaba. Una base con datos en estos modelos debe migrarlos antes de actualizar.

### Correos al cliente
- Preferencia por contacto "Quiere recibir documentos por correo". Está apagada por defecto y el cliente la cambia en el portal, en Contacto.
- Con la preferencia activa, al enviar un contrato o una orden de cambio sale el correo con el mismo PDF que se firma. Los avances publicados siguen la misma preferencia.
- Botón "Enviar por correo" en contrato, orden de cambio y proyecto (estado de cuenta).
- Plantillas editables en inglés y español. Requiere configurar un servidor de correo saliente.

### Diseño
- Consola con el mismo lenguaje visual del portal: lista única "Requiere atención" con avisos que se abren, y vista para teléfono.
- Reportes: encabezados numéricos alineados y estados y categorías con su nombre.

### Seguridad
- Reglas por empresa en hitos, líneas, créditos, aplicaciones de pago, versiones de documentos y costos.
- La consola filtra por empresa y comprueba el rol también al abrir un aviso.
- Un instalador ya no puede publicar archivos al cliente.
- Permisos que faltaban: ventas crea contactos y proyectos; el encargado de obra edita sus proyectos; contabilidad abre la consola.

### Correcciones
- "El cliente pide cambios" y "Rechazado" fallaban en los contratos.
- El filtro de proyectos activos omitía preparación y sustancialmente terminado.
- El saldo por acuerdo mostraba el estado interno en lugar de su nombre.

- La consola no se podía desplazar en pantallas de escritorio y ocultaba los proyectos activos.
- El calendario de cobros del proyecto mostraba hitos de revisiones sustituidas y de propuestas sin firmar.
- Etiquetas de estado cortadas en las listas, total sin sentido en la columna "Tarifa" y seis traducciones duplicadas.
- Pestañas del proyecto con nombres más cortos, para que quepan en un portátil.

### Nota de entorno
- En equipos sin CUPS (WSL, por ejemplo), `wkhtmltopdf` puede esperar 60 s por PDF. Se evita arrancando Odoo con `CUPS_SERVER=/tmp/no-cups.sock`.

## 21-12-2026 (v19.0.1.2) — Revisión de seguridad y rediseño Carbon del portal

### Portal del cliente: sistema visual Carbon (IBM)
- Tokens nuevos en `swd_portal/static/src/scss/swd_carbon.scss`: color (Carbon g10 en claro y g100 en oscuro), tipografía (IBM Plex Sans, 5 tamaños, 2 pesos), espaciado de 4 a 32 px, radios y movimiento de 150 a 240 ms, respetando `prefers-reduced-motion`.
- Todas las pantallas migradas: Mis proyectos, Resumen, Contratos, Contrato, Órdenes de cambio, Pagos, Calendario de ventanas, Avance, Documentos, Contacto y la barra lateral y superior.
- Una sola acción principal por pantalla. El resto son botones secundarios, terciarios o fantasma.
- El color solo indica significado: éxito, aviso, error o información. Los importes van alineados a la derecha con cifras tabulares.
- Estados vacíos con explicación. Los errores aparecen junto al campo sin borrar lo escrito. Los botones muestran carga y bloquean el doble envío.
- Accesibilidad: foco visible, `aria-current` en el menú y etiquetas accesibles en las descargas. Los controles miden 44 px en pantallas táctiles.
- Modo oscuro: el portal sigue la preferencia guardada en Odoo (cookie `color_scheme`). Sin preferencia, sigue la del dispositivo.
- Se deja de cargar la fuente Archivo y se elimina la plantilla `ledger_card`, reemplazada por `ledger_card_carbon`.

### Seguridad e integridad (revisión del backend)
- Contratos y órdenes de cambio: el estado solo cambia con los botones de acción. El calendario de hitos queda congelado una vez enviado al cliente.
- Las líneas de una orden de cambio solo se editan en borrador o con revisión solicitada.
- Las versiones firmadas solo se escriben por código y el texto del usuario se escapa en la copia HTML.
- Créditos:
  - Solo el gerente los aprueba o cancela, y quedan congelados al aprobarse.
  - Un crédito o descuento debe ser negativo y debe indicar el hito que reduce.
- Facturación:
  - Un anticipo ya no impide facturar un hito.
  - No se publica una factura de un hito no listo sin excepción autorizada.
  - La excepción la concede solo un gerente, con motivo.
  - Los límites se calculan sin impuestos.
- Pagos:
  - El dinero solo se aplica a acuerdos firmados.
  - Las aplicaciones revertidas no se borran.
  - Las notas de crédito de proveedor pagadas restan del flujo de caja.
- Costos: editar una asignación suelta no puede descuadrar el documento.
- Operaciones:
  - El instalador solo ve permisos, inspecciones, pendientes, avances y novedades de sus proyectos.
  - Solo el encargado de obra publica novedades.
  - Aprobar o pagar mano de obra requiere permiso, y lo aprobado queda congelado.
  - El avance está limitado al rango 0–100 %.
- La consola de oficina solo la abren ventas, contabilidad y gerencia.
- Datos sensibles por grupo:
  - Cuenta bancaria, utilidad, margen y flujo de caja: solo contabilidad.
  - Costos de aperturas, líneas, órdenes de cambio, contratos y proyectos: solo ventas, compras y contabilidad.
- Estimado → contrato: la unidad de medida se resuelve por referencia de la unidad, no por nombre traducido.
- Factura de proveedor sin orden de compra: la línea indica su contrato de costo (`x_cost_contract_id`), así el costo cae en el acuerdo correcto.

### Pantallas y datos de demostración
- Estimados: lista propia con cliente, expediente, vigencia, estado, total y contrato, y ayuda cuando está vacía.
- Aperturas: la lista general se agrupa por expediente y tiene ayuda cuando está vacía.
- Demo PRJ-0006: las aperturas siguen el flujo real (aprobadas → orden de compra al fabricante → recepción parcial → instalación), con costo; D02 queda en backorder.
- Demo: el estimado tiene vendedor de ventas y fecha de vigencia.
- Traducciones es_US de todos los textos nuevos.
- 54/54 pruebas en `swd_dev` y en una base instalada desde cero.

## 21-12-2026

- Modo oscuro del backend corregido. Odoo 19 Enterprise no marca `data-bs-theme`: carga el bundle `web.assets_web_dark`. Los colores de consola, tarjetas KPI y barras de avance pasan a variables CSS, y las versiones oscuras viven en `static/src/dark/*.dark.scss` (`swd_contract`, `swd_dashboard`).
- El portal del cliente usa la paleta oscura cuando el dispositivo la prefiere (`prefers-color-scheme`). Las etiquetas "Pagado"/"Firmado" y los textos con el color de acento se aclaran para mantener el contraste.
- Se quita la integración con CRM: el expediente nace del contacto o del estimado aceptado. `swd_base` deja de depender de `crm` y `swd_contract` de `sale_crm`. Se elimina el campo `x_lead_id`.
- Base `swd_dev`: se desinstalan CRM, Calendario, Tareas personales, Habilidades, Teletrabajo, Organigrama, Tableros, Autocompletar empresas y Constructor de PDF de cotización.
- Ventas, Compras, Inventario, Proyecto y Rastreador de enlaces quedan ocultos tras el grupo nuevo "Show standard Odoo apps": la app Construcción ya cubre esos procesos.
- No se usa pago en línea: no hay pasarelas activas. `payment` y `account_payment` siguen instalados porque Ventas los exige.
- Placeholders con la dirección real del piloto reemplazados por la ficticia (19 Sandpiper Curve).

## 20-12-2026

- Versión inicial de los 6 módulos SWD, datos de prueba y traducción es_US.
