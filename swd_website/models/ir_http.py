from odoo import models
from odoo.http import request


class IrHttp(models.AbstractModel):
    _inherit = "ir.http"

    @classmethod
    def _match(cls, path_info):
        """El visitante empieza en el idioma del sitio (inglés) y pasa al español solo si lo elige.

        Odoo toma el idioma del navegador para quien no ha entrado, aunque el sitio tenga apagada
        la redirección por idioma. Con una elección guardada o una sesión iniciada no se toca nada.
        """
        if not request.session.uid and not request.cookies.get("frontend_lang"):
            website = request.env["website"].sudo().get_current_website()
            if not website.auto_redirect_lang:
                request.update_context(lang=website.default_lang_id.code)
        return super()._match(path_info)
