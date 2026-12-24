import logging

from werkzeug.exceptions import Forbidden, NotFound, abort

from odoo import http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools.image import image_data_uri

from odoo.addons.portal.controllers.portal import CustomerPortal

_logger = logging.getLogger(__name__)

CONTRACT_VISIBLE = ("sent", "negotiation", "signed", "closed")
CO_VISIBLE = ("sent", "revision_requested", "approved", "rejected", "superseded")
PDF_REPORTS = {
    "contract": ("swd.contract", "swd_contract.action_report_swd_contract"),
    "co": ("swd.change.order", "swd_contract.action_report_swd_change_order"),
    "invoice": ("account.move", "swd_contract.action_report_swd_payment_request"),
    "receipt": ("account.payment", "swd_contract.action_report_swd_payment_receipt"),
    "statement": ("project.project", "swd_contract.action_report_swd_statement"),
    "summary": ("project.project", "swd_contract.action_report_swd_financial_summary"),
}
FINANCIAL_PAGES = ("contracts", "orders", "payments")
# Avisos que la página sabe mostrar: un texto libre en la URL permitiría suplantar mensajes.
NOTICE_CODES = ("signed", "declined", "changed", "signature", "reason", "refused", "sent", "note", "review")
INLINE_MIMETYPES = ("application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp")
CONTACT_MAX_LENGTH = 4000
# Página a la que se vuelve después de dejar una nota sobre cada cosa.
NOTE_PAGES = {"project": "", "contract": "/contract/{id}", "change_order": "/orders", "opening": "/schedule", "invoice": "/payments"}
REVIEWERS = ("owner", "representative")
RATING_VALUES = ("1", "2", "3", "4", "5")
# Quién de la oficina puede ver importes en la vista previa del portal.
FINANCIAL_GROUPS = ("swd_base.group_swd_sales", "swd_base.group_swd_accounting")
NOTE_FINANCIAL = ("contract", "change_order", "invoice")


class SwdPortal(CustomerPortal):
    """Every record is authorized on the server for the logged-in contact and project.

    Portal users have no model access to construction data: pages read with sudo()
    only after the access check, so a direct ID or URL never reaches another project.
    """

    # ------------------------------------------------------------------
    # Access helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _swd_apply_user_lang():
        """Con sitio web manda la dirección (/es/...). Sin él, el idioma que eligió el usuario."""
        lang = request.lang.code if getattr(request, "is_frontend", False) else request.env.user.lang
        if lang and request.env.context.get("lang") != lang:
            request.update_context(lang=lang)

    def _swd_accesses(self):
        self._swd_apply_user_lang()
        partner = request.env.user.partner_id
        return request.env["swd.portal.access"].sudo().search(
            [("x_partner_id", "=", partner.id), ("x_active", "=", True)]
        )

    def _swd_access(self, project_id):
        access = self._swd_accesses().filtered(lambda a: a.x_project_id.id == project_id)
        if not access:
            access = self._swd_office_preview(project_id)
        if not access:
            abort(self._swd_no_access_page())
        return access[:1]

    @staticmethod
    def _swd_office_preview(project_id):
        """La oficina abre los enlaces del correo y ve el portal del cliente, solo para mirar.

        Es un acceso en memoria: no se guarda, no firma y no envía nada en nombre del cliente.
        """
        accesses = request.env["swd.portal.access"].sudo()
        project = request.env["project.project"].browse(project_id).exists()
        user = request.env.user
        if not user._is_internal() or not project.x_is_swd or not project.has_access("read"):
            return accesses
        if request.httprequest.method == "POST":
            raise Forbidden()
        return accesses.new({
            "x_project_id": project.id, "x_partner_id": project.partner_id.id, "x_role": "viewer", "x_can_sign": False,
            "x_can_view_financials": any(user.has_group(group) for group in FINANCIAL_GROUPS),
        })

    @staticmethod
    def _swd_no_access_page():
        """Misma respuesta si el proyecto no existe o es de otro: no revela cuál de las dos."""
        company = request.env.company.sudo()
        page = request.render("swd_portal.page_no_access", {
            "company": company, "login": request.env.user.login, "target": request.httprequest.path,
        }, status=404)
        page.flatten()
        return page

    def _swd_check_financial(self, access):
        if not access.x_can_view_financials:
            raise Forbidden()

    def _swd_contract(self, project, contract_id):
        contract = request.env["swd.contract"].sudo().browse(contract_id).exists()
        if not contract or contract.x_project_id != project or contract.x_state not in CONTRACT_VISIBLE:
            raise NotFound()
        if not contract.x_portal_visible:
            raise NotFound()
        return contract

    def _swd_change_order(self, project, co_id):
        order = request.env["swd.change.order"].sudo().browse(co_id).exists()
        if not order or order.x_project_id != project or order.x_state not in CO_VISIBLE or not order.x_portal_visible:
            raise NotFound()
        return order

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if "swd_count" in counters:
            values["swd_count"] = len(self._swd_accesses())
        return values

    # ------------------------------------------------------------------
    # Page context
    # ------------------------------------------------------------------
    def _swd_values(self, access, page, **extra):
        project = access.x_project_id
        values = self._swd_base_values(project.company_id or request.env.company, page)
        values.update({
            "access": access,
            "preview": not access.id,
            "project": project,
            "currency": project.x_currency_id or values["currency"],
            "pending_orders": project.x_change_order_ids.filtered(lambda o: o.x_state == "sent" and o.x_portal_visible),
            "has_units": bool(project.x_opening_ids.filtered("x_portal_visible")),
            "client_notes": project.x_client_note_ids,
            "message": self._swd_notice(request.params),
        })
        values.update(extra)
        return values

    def _swd_base_values(self, company, page):
        """Values every portal page needs, with or without a selected project."""
        return {
            "page": page,
            "accesses": self._swd_accesses(),
            "project": False,
            "access": False,
            "preview": False,
            "company": company.sudo(),
            "currency": company.currency_id,
            "partner": request.env.user.partner_id,
            "lang_code": (request.env.context.get("lang") or "en_US")[:2],
            "pending_orders": request.env["swd.change.order"],
            "has_units": False,
            "image_data_uri": image_data_uri,
        }

    def _swd_render(self, template, access, page, **extra):
        return request.render(template, self._swd_values(access, page, **extra))

    # ------------------------------------------------------------------
    # Pages
    # ------------------------------------------------------------------
    @http.route()
    def home(self, **kw):
        """El cliente con obra entra directo a sus proyectos; la cuenta genérica de Odoo no le dice nada."""
        if self._swd_accesses():
            return request.redirect("/my/swd")
        return super().home(**kw)

    @http.route("/my/swd", type="http", auth="user", website=True, sitemap=False)
    def swd_projects(self, **kw):
        accesses = self._swd_accesses()
        if len(accesses) == 1 and not kw.get("all"):
            return request.redirect(f"/my/swd/{accesses.x_project_id.id}")
        projects = [
            {"access": access, "project": access.x_project_id,
             "fin": access.x_project_id._swd_financials() if access.x_can_view_financials else None}
            for access in accesses
        ]
        values = self._swd_base_values(request.env.company, "projects")
        values.update({"projects": projects, "totals": self._swd_totals(projects)})
        return request.render("swd_portal.page_projects", values)

    @staticmethod
    def _swd_totals(projects):
        financial = [p["fin"] for p in projects if p["fin"]]
        return {
            "current": sum(f["current"] for f in financial),
            "applied": sum(f["applied"] for f in financial),
            **{key: sum(f[key] for f in financial) for key in ("invoice_balance", "to_invoice", "overdue", "unapplied")},
        }

    @http.route("/my/swd/<int:project_id>", type="http", auth="user", website=True, sitemap=False)
    def swd_overview(self, project_id, **kw):
        access = self._swd_access(project_id)
        project = access.x_project_id
        fin = project._swd_financials() if access.x_can_view_financials else None
        rows = project._swd_agreement_rows() if access.x_can_view_financials else []
        units = project.x_opening_ids.filtered("x_portal_visible")
        installed = units.filtered(lambda u: u._swd_portal_stage() == "installed")
        return self._swd_render(
            "swd_portal.page_overview", access, "overview",
            fin=fin, rows=rows, units=units,
            units_total=sum(units.mapped("x_quantity")), units_installed=sum(installed.mapped("x_quantity")),
            open_invoices=self._swd_open_invoices(project),
            next_milestone=self._swd_next_milestone(project),
            trades=project.x_trade_ids.filtered("x_portal_visible"),
            updates=project.x_update_ids.filtered("x_published")[:6],
        )

    @staticmethod
    def _swd_notice(kw):
        code = kw.get("message")
        return code if code in NOTICE_CODES else False

    @staticmethod
    def _swd_is_client_receipt(payment):
        """Solo cobros del cliente: los pagos a proveedores del proyecto nunca salen en el portal."""
        return (payment.payment_type == "inbound" and payment.state in ("in_process", "paid")
                and payment.x_cash_state != "returned")

    def _swd_open_invoices(self, project):
        return project.x_invoice_ids.filtered(
            lambda m: m.state == "posted" and m.move_type == "out_invoice" and m.payment_state in ("not_paid", "partial")
        )

    def _swd_next_milestone(self, project):
        pending = project.x_milestone_ids.filtered(lambda m: m.x_is_active and m.x_state not in ("paid",))
        return pending.sorted(lambda m: (m.x_due_date or m.x_planned_date or m.create_date.date(), m.x_sequence))[:1]

    @http.route("/my/swd/<int:project_id>/contracts", type="http", auth="user", website=True, sitemap=False)
    def swd_contracts(self, project_id, **kw):
        access = self._swd_access(project_id)
        self._swd_check_financial(access)
        project = access.x_project_id
        contracts = project.x_contract_ids.filtered(lambda c: c.x_state in CONTRACT_VISIBLE and c.x_portal_visible)
        return self._swd_render("swd_portal.page_contracts", access, "contracts", contracts=contracts)

    @http.route("/my/swd/<int:project_id>/contract/<int:contract_id>", type="http", auth="user", website=True, sitemap=False)
    def swd_contract(self, project_id, contract_id, **kw):
        access = self._swd_access(project_id)
        self._swd_check_financial(access)
        contract = self._swd_contract(access.x_project_id, contract_id)
        orders = contract.x_change_order_ids.filtered(lambda o: o.x_state in CO_VISIBLE and o.x_portal_visible)
        return self._swd_render(
            "swd_portal.page_contract", access, "contracts", contract=contract, orders=orders,
            row=contract._swd_agreement_row(),
            credits=contract.x_adjustment_ids.filtered(lambda a: a.x_state == "approved" and a.x_portal_visible),
            message=self._swd_notice(kw),
        )

    @http.route("/my/swd/<int:project_id>/orders", type="http", auth="user", website=True, sitemap=False)
    def swd_orders(self, project_id, **kw):
        access = self._swd_access(project_id)
        self._swd_check_financial(access)
        orders = access.x_project_id.x_change_order_ids.filtered(
            lambda o: o.x_state in CO_VISIBLE and o.x_portal_visible
        ).sorted(lambda o: (-o.x_number, -o.x_revision))
        return self._swd_render(
            "swd_portal.page_orders", access, "orders",
            orders=orders, current=orders.filtered(lambda o: o.x_state != "superseded"),
            history=orders.filtered(lambda o: o.x_state == "superseded"),
            message=self._swd_notice(kw),
        )

    @http.route("/my/swd/<int:project_id>/payments", type="http", auth="user", website=True, sitemap=False)
    def swd_payments(self, project_id, **kw):
        access = self._swd_access(project_id)
        self._swd_check_financial(access)
        project = access.x_project_id
        invoices = project.x_invoice_ids.filtered(
            lambda m: m.state == "posted" and m.move_type in ("out_invoice", "out_refund")
        ).sorted("invoice_date", reverse=True)
        payments = project.x_payment_ids.filtered(self._swd_is_client_receipt).sorted("date", reverse=True)
        return self._swd_render(
            "swd_portal.page_payments", access, "payments",
            fin=project._swd_financials(), rows=project._swd_agreement_rows(include_pending=False),
            invoices=invoices, payments=payments, open_invoices=self._swd_open_invoices(project),
        )

    @http.route("/my/swd/<int:project_id>/schedule", type="http", auth="user", website=True, sitemap=False)
    def swd_schedule(self, project_id, **kw):
        access = self._swd_access(project_id)
        units = access.x_project_id.x_opening_ids.filtered("x_portal_visible")
        return self._swd_render(
            "swd_portal.page_schedule", access, "schedule", units=units, **self._swd_unit_counts(units))

    @staticmethod
    def _swd_unit_counts(units):
        """Piezas por etapa para el filtro, y las que no se pueden dibujar."""
        by_stage = dict.fromkeys(("installed", "delivered", "pending"), 0)
        for unit in units:
            by_stage[unit._swd_portal_stage()] += unit.x_quantity
        undrawn = units.filtered(lambda u: not u._swd_drawing())
        return {"qty": sum(by_stage.values()), "by_stage": by_stage, "undrawn": sum(undrawn.mapped("x_quantity"))}

    @http.route("/my/swd/<int:project_id>/progress", type="http", auth="user", website=True, sitemap=False)
    def swd_progress(self, project_id, **kw):
        access = self._swd_access(project_id)
        project = access.x_project_id
        permits = project.x_permit_ids.filtered("x_portal_visible")
        return self._swd_render(
            "swd_portal.page_progress", access, "progress",
            trades=project.x_trade_ids.filtered("x_portal_visible"),
            updates=project.x_update_ids.filtered("x_published"),
            permits=permits.filtered(lambda p: p.x_kind != "inspection"),
            inspections=permits.filtered(lambda p: p.x_kind == "inspection"),
            punch=project.x_punch_ids.filtered("x_portal_visible"),
        )

    @http.route("/my/swd/<int:project_id>/documents", type="http", auth="user", website=True, sitemap=False)
    def swd_documents(self, project_id, **kw):
        access = self._swd_access(project_id)
        project = access.x_project_id
        docs = request.env["ir.attachment"].sudo().search(
            [("x_swd_project_id", "=", project.id), ("x_swd_published", "=", True)],
            order="x_swd_doc_date desc, id desc",
        )
        return self._swd_render("swd_portal.page_documents", access, "documents", docs=docs)

    @http.route("/my/swd/<int:project_id>/contact", type="http", auth="user", website=True, sitemap=False, methods=["GET", "POST"])
    def swd_contact(self, project_id, **kw):
        access = self._swd_access(project_id)
        text = (kw.get("message") or "").strip()[:CONTACT_MAX_LENGTH]
        if request.httprequest.method == "POST" and text:
            subject = (kw.get("subject") or "")[:120]
            self._swd_leave_note(access.x_project_id, "project", text, subject)
            # Redirigir tras el POST evita que recargar la página duplique el mensaje.
            return request.redirect(f"/my/swd/{project_id}/contact?message=sent")
        return self._swd_render("swd_portal.page_contact", access, "contact", sent=self._swd_notice(kw) == "sent",
                                email_docs=request.env.user.partner_id.x_swd_email_docs)

    @http.route("/my/swd/<int:project_id>/review", type="http", auth="user", website=True, sitemap=False, methods=["POST"])
    def swd_review(self, project_id, rating=None, body=None, public=None, **kw):
        """Reseña al terminar la obra; se enseña a otros solo si el cliente lo marca."""
        access = self._swd_access(project_id)
        project, text = access.x_project_id, (body or "").strip()[:CONTACT_MAX_LENGTH]
        if access.x_role not in REVIEWERS or not project._swd_can_review():
            raise Forbidden()
        if rating not in RATING_VALUES or not text:
            return request.redirect(f"/my/swd/{project_id}#review")
        project._swd_save_review(request.env.user.partner_id, rating, text, bool(public))
        return request.redirect(f"/my/swd/{project_id}?message=review")

    @staticmethod
    def _swd_leave_note(record, kind, text, subject=False):
        request.env["swd.client.note"].sudo()._swd_create_from_client(
            record, kind, request.env.user.partner_id, text, subject)

    @http.route("/my/swd/<int:project_id>/note", type="http", auth="user", website=True, sitemap=False, methods=["POST"])
    def swd_note(self, project_id, kind=None, record_id=None, body=None, **kw):
        """Nota del cliente sobre algo que puede ver: si no puede abrirlo, tampoco puede comentarlo."""
        access = self._swd_access(project_id)
        if kind not in NOTE_PAGES or not (record_id or "").isdecimal():
            raise NotFound()
        record = self._swd_note_record(access, kind, int(record_id))
        text = (body or "").strip()[:CONTACT_MAX_LENGTH]
        if text:
            self._swd_leave_note(record, kind, text)
        page = NOTE_PAGES[kind].format(id=record.id)
        code = "?message=note" if text else ""
        anchor = f"notes_{kind}_{record.id}" if kind == "change_order" else f"notes_{kind}"
        return request.redirect(f"/my/swd/{project_id}{page}{code}#{anchor}")

    def _swd_note_record(self, access, kind, record_id):
        project = access.x_project_id
        if kind in NOTE_FINANCIAL:
            self._swd_check_financial(access)
        if kind == "contract":
            return self._swd_contract(project, record_id)
        if kind == "change_order":
            return self._swd_change_order(project, record_id)
        if kind == "invoice":
            return self._swd_pdf_record(project, kind, "account.move", record_id)
        visible = project if kind == "project" else project.x_opening_ids.filtered("x_portal_visible")
        record = visible.filtered(lambda r: r.id == record_id)
        if not record:
            raise NotFound()
        return record

    @http.route("/my/swd/<int:project_id>/email-preference", type="http", auth="user", website=True, sitemap=False, methods=["POST"])
    def swd_email_preference(self, project_id, **kw):
        """El cliente decide si recibe documentos y avisos por correo; solo cambia su propio contacto."""
        self._swd_access(project_id)
        request.env.user.partner_id.sudo().x_swd_email_docs = bool(kw.get("email_docs"))
        return request.redirect(f"/my/swd/{project_id}/contact")

    # ------------------------------------------------------------------
    # Signatures and decisions
    # ------------------------------------------------------------------
    @staticmethod
    def _swd_signature_payload(data_url):
        if not data_url or "," not in data_url:
            return None
        return data_url.split(",", 1)[1]

    def _swd_sign_data(self, kw):
        return {
            "name": kw.get("name", ""),
            "signature": self._swd_signature_payload(kw.get("signature")),
            "ip": request.httprequest.remote_addr,
            "partner": request.env.user.partner_id,
            "channel": "portal",
        }

    def _swd_require_signer(self, access):
        # Quien firma debe poder ver el importe que aprueba.
        if not access.x_can_sign:
            raise Forbidden()
        self._swd_check_financial(access)

    def _swd_check_signature(self, record, kw):
        """Valida en el servidor lo que el navegador ya pide: versión vista, firma dibujada y consentimiento."""
        if kw.get("token") != record._swd_sign_token():
            return "changed"
        payload = self._swd_signature_payload(kw.get("signature"))
        if not payload or not (kw.get("name") or "").strip() or not kw.get("consent"):
            return "signature"
        return False

    def _swd_sign_record(self, record, kw):
        """Firma y devuelve el código de aviso para la página."""
        problem = self._swd_check_signature(record, kw)
        if problem:
            return problem
        try:
            record._swd_sign(self._swd_sign_data(kw))
        except UserError as error:
            _logger.info("SWD portal signature refused on %s: %s", record.display_name, error)
            return "refused"
        return "signed"

    @http.route("/my/swd/<int:project_id>/co/<int:co_id>/sign", type="http", auth="user", website=True, sitemap=False, methods=["POST"])
    def swd_sign_change_order(self, project_id, co_id, **kw):
        access = self._swd_access(project_id)
        self._swd_require_signer(access)
        order = self._swd_change_order(access.x_project_id, co_id)
        code = self._swd_sign_record(order, kw)
        return request.redirect(f"/my/swd/{project_id}/orders?message={code}")

    @http.route("/my/swd/<int:project_id>/co/<int:co_id>/decline", type="http", auth="user", website=True, sitemap=False, methods=["POST"])
    def swd_decline_change_order(self, project_id, co_id, **kw):
        access = self._swd_access(project_id)
        self._swd_require_signer(access)
        order = self._swd_change_order(access.x_project_id, co_id)
        comment = (kw.get("comment") or "").strip()[:CONTACT_MAX_LENGTH]
        if not comment:
            return request.redirect(f"/my/swd/{project_id}/orders?message=reason")
        try:
            if kw.get("decision") == "revision":
                order._swd_request_revision(comment)
            else:
                order._swd_reject(comment)
        except UserError as error:
            _logger.info("SWD portal decline refused on %s: %s", order.display_name, error)
            return request.redirect(f"/my/swd/{project_id}/orders?message=refused")
        return request.redirect(f"/my/swd/{project_id}/orders?message=declined")

    @http.route("/my/swd/<int:project_id>/contract/<int:contract_id>/sign", type="http", auth="user", website=True, sitemap=False, methods=["POST"])
    def swd_sign_contract(self, project_id, contract_id, **kw):
        access = self._swd_access(project_id)
        self._swd_require_signer(access)
        contract = self._swd_contract(access.x_project_id, contract_id)
        code = self._swd_sign_record(contract, kw)
        return request.redirect(f"/my/swd/{project_id}/contract/{contract_id}?message={code}")

    # ------------------------------------------------------------------
    # Files and PDFs
    # ------------------------------------------------------------------
    @http.route("/my/swd/<int:project_id>/file/<int:attachment_id>", type="http", auth="user")
    def swd_file(self, project_id, attachment_id, download=None, **kw):
        access = self._swd_access(project_id)
        attachment = request.env["ir.attachment"].sudo().browse(attachment_id).exists()
        if not attachment or not attachment.x_swd_published or attachment.x_swd_project_id != access.x_project_id:
            raise NotFound()
        stream = request.env["ir.binary"]._get_stream_from(attachment)
        # HTML, SVG y otros tipos activos se descargan: nunca se ejecutan en el dominio del portal.
        inline = attachment.mimetype in INLINE_MIMETYPES and not download
        response = stream.get_response(as_attachment=not inline)
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @http.route("/my/swd/<int:project_id>/pdf/<string:kind>/<int:record_id>", type="http", auth="user")
    def swd_pdf(self, project_id, kind, record_id, **kw):
        access = self._swd_access(project_id)
        self._swd_check_financial(access)
        if kind not in PDF_REPORTS:
            raise NotFound()
        model, report = PDF_REPORTS[kind]
        record = self._swd_pdf_record(access.x_project_id, kind, model, record_id)
        pdf, _fmt = request.env["ir.actions.report"].sudo()._render_qweb_pdf(report, record.ids)
        filename = f"{kind}-{record.display_name}.pdf".replace("/", "-").replace(" ", "_")
        headers = [
            ("Content-Type", "application/pdf"),
            ("Content-Length", len(pdf)),
            ("Content-Disposition", f'inline; filename="{filename}"'),
        ]
        return request.make_response(pdf, headers=headers)

    def _swd_pdf_record(self, project, kind, model, record_id):
        if kind == "contract":
            return self._swd_contract(project, record_id)
        if kind == "co":
            return self._swd_change_order(project, record_id)
        record = request.env[model].sudo().browse(record_id).exists()
        if kind in ("statement", "summary"):
            valid = record == project
        elif kind == "invoice":
            valid = (record and record.x_project_id == project and record.state == "posted"
                     and record.move_type in ("out_invoice", "out_refund"))
        else:
            valid = record and record.x_project_id == project and self._swd_is_client_receipt(record)
        if not valid:
            raise NotFound()
        return record

    # ------------------------------------------------------------------
    # Language
    # ------------------------------------------------------------------
    @http.route("/my/swd/lang/<string:code>", type="http", auth="user")
    def swd_lang(self, code, redirect="/my/swd", **kw):
        langs = request.env["res.lang"].sudo().search([("active", "=", True)])
        target = langs.filtered(lambda lang: len(code) == 2 and lang.code[:2] == code)[:1]
        if target:
            request.env.user.sudo().lang = target.code
            # La redirección se escribe en el idioma recién elegido, no en el de la página anterior.
            request.lang = request.env["res.lang"]._get_data(code=target.code)
        if not redirect.startswith("/my/swd") or "//" in redirect or "\\" in redirect:
            redirect = "/my/swd"
        response = request.redirect(redirect)
        if target:
            response.set_cookie("frontend_lang", target.code)
        return response
