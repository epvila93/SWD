from odoo.api import Environment, SUPERUSER_ID

TEMPLATES = (
    "swd_operations.mail_template_client_note",
)


def migrate(cr, version):
    """Las plantillas son noupdate: sin esto una base ya instalada seguiría enviando los correos viejos.

    Se restablecen una sola vez; lo que la oficina cambie después se respeta.
    """
    env = Environment(cr, SUPERUSER_ID, {})
    for xmlid in TEMPLATES:
        template = env.ref(xmlid, raise_if_not_found=False)
        if template:
            template.reset_template()
