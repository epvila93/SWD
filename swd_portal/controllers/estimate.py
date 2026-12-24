import logging
from urllib.parse import urlencode

from werkzeug.exceptions import NotFound

from odoo import http
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.http import request
from odoo.tools import consteq, float_compare

from odoo.addons.sale.controllers.portal import CustomerPortal

_logger = logging.getLogger(__name__)

NAME_MAX_LENGTH = 120
COMMENT_MAX_LENGTH = 4000
PHOTO_WIDTH = 1200
NOTICE_CODES = ("approved", "question", "changed", "name", "refused")


class SwdEstimatePortal(CustomerPortal):
    """Estimado para quien todavía no es cliente: se abre con el enlace del correo, sin usuario."""

    def _swd_estimate(self, order_id, access_token):
        try:
            order = self._document_check_access("sale.order", order_id, access_token)
        except (AccessError, MissingError):
            raise NotFound() from None
        hidden = order.x_estimate_state in ("draft", "lost") and not request.env.user._is_internal()
        if not order.x_is_estimate or hidden or order.sudo()._swd_is_private():
            raise NotFound()
        lang = order.partner_id.lang or "en_US"
        request.update_context(lang=lang)
        return order.with_context(lang=lang)

    @http.route()
    def portal_order_page(self, order_id, *args, access_token=None, **kw):
        """La página genérica de Odoo abre con el mismo enlace: un estimado siempre pasa por la nuestra."""
        if request.env["sale.order"].sudo().browse(order_id).exists().x_is_estimate:
            return request.redirect(f"/my/estimate/{order_id}?{urlencode({'access_token': access_token or ''})}")
        return super().portal_order_page(order_id, *args, access_token=access_token, **kw)

    @staticmethod
    def _swd_back(order, code):
        return request.redirect(order.get_portal_url(query_string=f"&message={code}"))

    @staticmethod
    def _swd_closed_estimate(order_id, access_token):
        """El enlace era bueno pero el acuerdo ya se firmó: se explica, sin enseñar nada del documento."""
        order = request.env["sale.order"].sudo().browse(order_id).exists()
        tokens = [token for token in (order.x_closed_token, order.access_token) if token]
        known = access_token and any(consteq(token, access_token) for token in tokens)
        return order if known and order._swd_is_private() else False

    @staticmethod
    def _swd_unavailable(order_id, access_token):
        """Motivo por el que un enlace auténtico no abre ahora mismo: el cliente merece una explicación, no un 404."""
        order = request.env["sale.order"].sudo().browse(order_id).exists()
        known = order.x_is_estimate and order.access_token and access_token and consteq(order.access_token, access_token)
        if known and order.x_estimate_state in ("draft", "lost") and not request.env.user._is_internal():
            return order
        return order.browse()

    @staticmethod
    def _swd_notice_page(reason, order=None, status=200):
        company = order.company_id if order else request.env.company.sudo()
        if order:
            request.update_context(lang=order.partner_id.lang or "en_US")
        return request.render("swd_portal.page_estimate_unavailable", {"company": company, "reason": reason}, status=status)

    @staticmethod
    def _swd_works(order):
        works = request.env["swd.gallery.work"]
        return works._swd_published(order.company_id).with_context(lang=order.env.lang) if order.x_show_gallery else works

    @http.route("/my/estimate/<int:order_id>", type="http", auth="public", website=True, sitemap=False)
    def swd_estimate(self, order_id, access_token=None, message=None, **kw):
        closed = self._swd_closed_estimate(order_id, access_token)
        if closed:
            request.update_context(lang=closed.partner_id.lang or "en_US")
            return request.render("swd_portal.page_estimate_private", {"company": closed.company_id})
        waiting = self._swd_unavailable(order_id, access_token)
        if waiting:
            return self._swd_notice_page(waiting.x_estimate_state, waiting)
        try:
            order = self._swd_estimate(order_id, access_token)
        except NotFound:
            return self._swd_notice_page("link", status=404)
        return request.render("swd_portal.page_estimate", {
            "order": order, "company": order.company_id, "currency": order.currency_id, "token": access_token or "",
            "message": message if message in NOTICE_CODES else False,
            "lines": order.order_line.filtered(lambda l: not l.display_type),
            "notes": order.order_line.filtered(lambda l: l.display_type == "line_note"),
            "can_answer": order._swd_client_can_answer(), "works": self._swd_works(order),
        })

    @http.route("/my/estimate/<int:order_id>/gallery", type="http", auth="public", website=True, sitemap=False)
    def swd_estimate_gallery(self, order_id, access_token=None, **kw):
        try:
            order = self._swd_estimate(order_id, access_token)
            works = self._swd_works(order)
        except NotFound:
            works = False
        if not works:
            # El enlace de la galería también va en el correo: la página del estimado explica qué pasó.
            return request.redirect(f"/my/estimate/{order_id}?{urlencode({'access_token': access_token or ''})}")
        return request.render("swd_portal.page_gallery", {
            "order": order, "company": order.company_id, "token": access_token or "", "works": works,
        })

    @http.route("/my/estimate/<int:order_id>/photo/<int:work_id>/<int:photo_id>", type="http", auth="public")
    def swd_estimate_photo(self, order_id, work_id, photo_id, access_token=None, **kw):
        """Solo fotos de trabajos publicados: un número cambiado en la dirección no abre otro archivo."""
        order = self._swd_estimate(order_id, access_token)
        work = self._swd_works(order).filtered(lambda w: w.id == work_id)
        photo = work._swd_photos().filtered(lambda p: p.id == photo_id)
        if not photo:
            raise NotFound()
        stream = request.env["ir.binary"]._get_image_stream_from(photo, "raw", width=PHOTO_WIDTH, height=PHOTO_WIDTH)
        response = stream.get_response()
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @http.route("/my/estimate/<int:order_id>/pdf", type="http", auth="public")
    def swd_estimate_pdf(self, order_id, access_token=None, **kw):
        order = self._swd_estimate(order_id, access_token)
        return self._show_report(
            model=order, report_type="pdf", report_ref="swd_contract.action_report_swd_estimate", download=True,
        )

    @http.route("/my/estimate/<int:order_id>/approve", type="http", auth="public", website=True, sitemap=False, methods=["POST"])
    def swd_estimate_approve(self, order_id, access_token=None, **kw):
        order = self._swd_estimate(order_id, access_token)
        name = (kw.get("name") or "").strip()[:NAME_MAX_LENGTH]
        if not name:
            return self._swd_back(order, "name")
        if not order._swd_client_can_answer():
            return self._swd_back(order, "refused")
        if not self._swd_same_total(order, kw.get("total")):
            return self._swd_back(order, "changed")
        try:
            order._swd_client_approve(name)
        except UserError as error:
            _logger.info("SWD estimate approval refused on %s: %s", order.name, error)
            return self._swd_back(order, "refused")
        return self._swd_back(order, "approved")

    @staticmethod
    def _swd_same_total(order, seen):
        """Se aprueba el precio que estaba en pantalla, no uno cambiado mientras el cliente leía."""
        try:
            return not float_compare(float(seen), order.amount_total, precision_digits=2)
        except (TypeError, ValueError):
            return False

    @http.route("/my/estimate/<int:order_id>/question", type="http", auth="public", website=True, sitemap=False, methods=["POST"])
    def swd_estimate_question(self, order_id, access_token=None, **kw):
        order = self._swd_estimate(order_id, access_token)
        comment = (kw.get("comment") or "").strip()[:COMMENT_MAX_LENGTH]
        if not comment or not order._swd_client_can_answer():
            return self._swd_back(order, "refused")
        order.message_post(
            body=comment, author_id=order.partner_id.id, message_type="comment", subtype_xmlid="mail.mt_comment",
        )
        return self._swd_back(order, "question")
