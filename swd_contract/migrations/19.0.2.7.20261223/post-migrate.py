from odoo.api import Environment, SUPERUSER_ID

TEMPLATES = (
    "swd_contract.mail_template_swd_contract",
    "swd_contract.mail_template_swd_change_order",
    "swd_contract.mail_template_estimate",
    "swd_contract.mail_template_project",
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
