# SWD Website (`swd_website`)

Sitio web público de la empresa dentro de Odoo, con el contenido y la imagen de sfwindowdoors.com.

## Funcionalidad

- Páginas con las mismas direcciones del sitio anterior: `/`, `/about-us`, `/services`, `/gallery-projects`, `/contact`.
- Formulario de estimado gratis: avisa por correo, aparece en la consola y con un botón crea el cliente e inicia el estimado.
- La galería suma los trabajos publicados en Proyectos → Proyectos realizados.
- Reseñas: solo las que un cliente escribió en su portal y aceptó mostrar. Sin reseñas, la sección no aparece.
- Teléfono, correo, dirección y licencia se leen de la empresa (Ajustes): se cambian una sola vez.
- Inglés por defecto y español si el visitante lo elige. Botones de llamar y pedir estimado fijos en el teléfono.
- Ficha de negocio local para buscadores (schema.org) y mapa del sitio.

## Contenido que debe confirmar la empresa

- "5+ years", "leading provider", productos certificados y financiamiento: vienen del sitio anterior.
- Los cuatro pasos de "How your project works" y las preguntas frecuentes son textos nuevos.
- No se copiaron los testimonios de muestra ni "5 Star Service": no hay reseñas que los respalden.

## Requisitos

- Odoo 19 Community (`website`), `swd_portal` y `swd_dashboard`. Traducción: `i18n/es_US.po`.

## Pruebas

    python odoo-bin -c configs/swd.conf -d swd_dev -u swd_website --test-enable --test-tags /swd_website --stop-after-init
