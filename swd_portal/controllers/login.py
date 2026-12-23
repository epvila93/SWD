from odoo import http
from odoo.http import request

from odoo.addons.web.controllers.home import Home

DEFAULT_LANG = "en_US"


class SwdLogin(Home):
    @http.route()
    def web_login(self, *args, **kw):
        """Quien tiene su portal en español lo ve en español, aunque antes visitara el sitio en inglés.

        Al revés no se toca: si eligió español en el sitio, sigue en español al entrar.
        """
        response = super().web_login(*args, **kw)
        user = request.env["res.users"].sudo().browse(request.session.uid or 0).exists()
        if request.httprequest.method == "POST" and user.share and user.lang and user.lang != DEFAULT_LANG:
            response.set_cookie("frontend_lang", user.lang)
        return response
