from odoo.api import Environment, SUPERUSER_ID


def migrate(cr, version):
    """Al actualizar, Odoo conserva la traducción anterior aunque cambie el texto original.

    Sin esto el menú "Money" seguiría llamándose "Informes" en español. Se recargan una sola vez.
    """
    env = Environment(cr, SUPERUSER_ID, {})
    modules = env["ir.module.module"].search([("name", "=like", "swd\\_%"), ("state", "=", "installed")])
    langs = [code for code, _name in env["res.lang"].get_installed() if code.startswith("es")]
    if langs:
        modules._update_translations(filter_lang=langs, overwrite=True)
