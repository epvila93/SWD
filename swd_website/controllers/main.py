from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request
from odoo.tools import single_email_re

from ..models.swd_web_request import SERVICES

LIMITS = {"name": 120, "phone": 40, "email": 254, "city": 80, "message": 4000}
PHOTO_WIDTH = 1600


class SwdWebsite(http.Controller):
    """Páginas del sitio que leen datos vivos: galería y solicitud de estimado."""

    @http.route("/gallery-projects", type="http", auth="public", website=True, sitemap=True)
    def swd_gallery(self, **kw):
        return request.render("swd_website.page_gallery", {"works": request.website._swd_works()})

    @http.route("/gallery-projects/photo/<int:work_id>/<int:photo_id>", type="http", auth="public")
    def swd_gallery_photo(self, work_id, photo_id, **kw):
        """Solo fotos de trabajos publicados: un número cambiado en la dirección no abre otro archivo."""
        work = request.env["swd.gallery.work"].sudo().search([("id", "=", work_id), ("x_published", "=", True)])
        photo = work._swd_photos().filtered(lambda p: p.id == photo_id)
        if not photo:
            raise NotFound()
        stream = request.env["ir.binary"]._get_image_stream_from(photo, "raw", width=PHOTO_WIDTH, height=PHOTO_WIDTH)
        response = stream.get_response()
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @http.route("/contact", type="http", auth="public", website=True, sitemap=True)
    def swd_contact(self, service=None, sent=None, **kw):
        return self._swd_contact_page({"service": service}, sent=bool(sent))

    @http.route("/contact/request", type="http", auth="public", website=True, sitemap=False, methods=["POST"])
    def swd_contact_request(self, **post):
        values = {key: (post.get(key) or "").strip()[:limit] for key, limit in LIMITS.items()}
        values["service"] = post.get("service") if post.get("service") in dict(SERVICES) else "other"
        # Campo invisible para personas: si viene lleno, es un robot. Se le responde como si todo fuera bien.
        if post.get("company_site"):
            return request.redirect("/contact?sent=1#request")
        error = self._swd_request_error(values)
        if error:
            return self._swd_contact_page(values, error=error)
        web_requests = request.env["swd.web.request"]
        web_requests._swd_create_from_web(
            {**{f"x_{key}": value for key, value in values.items()}, "x_lang": request.lang.code}, request.website.company_id)
        return request.redirect("/contact?sent=1#request")

    def _swd_request_error(self, values):
        if not values["name"]:
            return "name"
        if not single_email_re.match(values["email"]):
            return "email"
        return "busy" if request.env["swd.web.request"]._swd_limit_reached() else False

    def _swd_contact_page(self, values, sent=False, error=False):
        services = request.env["swd.web.request"]._fields["x_service"]._description_selection(request.env)
        return request.render("swd_website.page_contact", {"form": values, "services": services, "sent": sent, "error": error})
