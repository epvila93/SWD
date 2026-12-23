from odoo import api, fields, models
from odoo.exceptions import AccessError

KPI_KEYS = ("current", "applied", "contract_balance", "invoice_balance", "overdue", "eligible", "unapplied")


class ProjectProject(models.Model):
    _inherit = "project.project"

    def _swd_check_console(self):
        if not any(self.env.user.has_group(g) for g in ("swd_base.group_swd_sales", "swd_base.group_swd_accounting")):
            raise AccessError(self.env._("The office console is for sales, accounting and managers."))

    @api.model
    def swd_dashboard_data(self):
        """Return the office console payload; every figure is derived from records, never typed in."""
        self._swd_check_console()
        # Totals cover every file (a finished job can still owe money); the list shows open work only.
        # Cifras derivadas de facturas y pagos: ventas no lee esos modelos, por eso se calculan con sudo
        # después de comprobar el grupo. sudo ignora las reglas por empresa, así que el filtro va en el dominio.
        files = [("x_is_swd", "=", True), ("company_id", "in", self.env.companies.ids + [False])]
        rows = [project._swd_dashboard_row() for project in self.sudo().search(files)]
        return {
            "cutoff": fields.Date.to_string(fields.Date.context_today(self)),
            "company": self.env.company.name,
            "currency": self._swd_currency_payload(),
            "totals": {key: sum(row["fin"][key] for row in rows) for key in KPI_KEYS},
            "projects": [row for row in rows if not row["completed"]],
            "attention": self._swd_dashboard_attention(),
            "allowed": self._swd_allowed_actions(),
            "project_view_id": self.env.ref("swd_base.swd_project_view_form").id,
        }

    def _swd_currency_payload(self):
        currency = self.env.company.currency_id
        return {"symbol": currency.symbol, "position": currency.position, "digits": currency.decimal_places}

    def _swd_dashboard_row(self):
        fin = self._swd_financials()
        return {
            "id": self.id,
            "code": self.x_code or "",
            "name": self.name,
            "client": self.partner_id.name or "",
            "status": dict(self._fields["x_physical_status"]._description_selection(self.env)).get(
                self.x_physical_status, ""
            ),
            "progress": self.x_physical_progress,
            "completed": self.x_physical_status == "completed",
            "fin": {key: fin[key] for key in KPI_KEYS + ("paid_pct",)},
        }

    @api.model
    def _swd_dashboard_alerts(self):
        """Registros que piden acción, por tipo. Aviso interno: nada de esto se envía al cliente.

        Quien no puede leer un modelo igual recibe el conteo: así sabe que hay algo pendiente, sin ver el detalle.
        """
        def find(model, domain):
            records = self.env[model]
            if records.has_access("read"):
                return records.search(domain)
            company = next((f for f in ("company_id", "x_company_id") if f in records._fields), "x_project_id.company_id")
            return records.sudo().search(domain + [(company, "in", self.env.companies.ids + [False])])

        estimates = find("sale.order", [("x_is_estimate", "=", True), ("x_estimate_state", "in", ("sent", "approved"))])
        return {
            "approved_estimates": estimates.filtered(lambda e: e.x_estimate_state == "approved"),
            "sent_estimates": estimates.filtered(lambda e: e.x_estimate_state == "sent"),
            "compliance": find("swd.compliance.doc", []).filtered(lambda d: d.x_status != "current"),
            "client_notes": find("swd.client.note", [("x_state", "=", "open")]),
            "unsigned_contracts": find("swd.contract", [("x_state", "in", ("sent", "negotiation"))]),
            "unsigned_orders": find("swd.change.order", [("x_state", "in", ("sent", "revision_requested"))]),
            "eligible": find("swd.milestone", [("x_state", "in", ("eligible", "partially_invoiced"))]),
            "pending_cash": find("account.payment", [("x_cash_state", "=", "pending")]),
            "late_orders": find("purchase.order", [("x_project_id", "!=", False)]).filtered("x_is_late"),
            "revised_openings": find("swd.opening", [("x_revision_alert", "=", True)]),
            "open_punch": find("swd.punch.item", [("x_state", "in", ("open", "in_progress"))]),
        }

    def _swd_alert_labels(self):
        """Texto, gravedad y campo de importe de cada aviso, en el orden en que se muestran."""
        return {
            "compliance": (self.env._("Company documents expired or about to expire"), "danger", None),
            "late_orders": (self.env._("Late supplier orders"), "danger", None),
            "client_notes": (self.env._("Client notes to answer"), "warning", None),
            "approved_estimates": (self.env._("Approved estimates to convert"), "warning", "amount_total"),
            "sent_estimates": (self.env._("Estimates waiting for the client"), "info", "amount_total"),
            "unsigned_contracts": (self.env._("Contracts waiting for signature"), "warning", "x_proposed_amount"),
            "unsigned_orders": (self.env._("Change orders waiting for the client"), "warning", "x_amount"),
            "eligible": (self.env._("Milestones ready to invoice"), "info", "x_to_invoice_amount"),
            "pending_cash": (self.env._("Payments to verify"), "warning", "amount"),
            "revised_openings": (self.env._("Measurements changed after ordering"), "warning", None),
            "open_punch": (self.env._("Open punch list items"), "info", None),
        }

    @api.model
    def _swd_dashboard_attention(self):
        alerts, rows = self._swd_dashboard_alerts(), []
        for kind, (label, level, amount_field) in self._swd_alert_labels().items():
            records = alerts[kind]
            if not records:
                continue
            can_open = self.env[records._name].has_access("read")
            rows.append({
                "kind": kind, "label": label, "level": level, "count": len(records), "can_open": can_open,
                "amount": sum(records.mapped(amount_field)) if amount_field else 0.0,
                "detail": " · ".join(records[:3].mapped("x_title" if records._name == "sale.order" else "display_name")) if can_open else "",
            })
        return rows

    @api.model
    def swd_alert_action(self, kind):
        """Abre la lista (o la ficha, si es una sola) detrás de un aviso de la consola."""
        self._swd_check_console()
        records = self._swd_dashboard_alerts()[kind].sudo(False)
        action = {"type": "ir.actions.act_window", "name": self._swd_alert_labels()[kind][0],
                  "res_model": records._name, "views": [(False, "list"), (False, "form")],
                  "domain": [("id", "in", records.ids)]}
        if records._name == "sale.order":
            views = ("sale_order_view_list_swd_estimate", "sale_order_view_form_swd_estimate")
            action["views"] = [(self.env.ref(f"swd_contract.{name}").id, kind) for name, kind in zip(views, ("list", "form"))]
        if len(records) == 1:
            action.update({"views": action["views"][1:], "res_id": records.id})
        return action

    @api.model
    def _swd_allowed_actions(self):
        """Cada persona ve solo los botones que puede usar."""
        user = self.env.user
        allowed = ["client", "file", "estimate", "change_order"] if user.has_group("swd_base.group_swd_sales") else []
        if self.env["swd.opening"].has_access("create"):
            allowed.append("opening")
        if user.has_group("swd_base.group_swd_accounting"):
            allowed.append("payment")
        return allowed

    @api.model
    def swd_quick_action(self, kind):
        """Devuelve la acción de cada botón de la consola; todas abren un diálogo corto salvo el estimado."""
        actions = {
            "client": "swd_contract.action_swd_client_wizard",
            "file": "swd_contract.action_swd_project_wizard",
            "change_order": "swd_contract.action_swd_change_order_quick",
            "payment": "swd_contract.action_swd_payment_split_wizard",
            "opening": "swd_operations.action_swd_opening_quick",
        }
        if kind == "estimate":
            return {"type": "ir.actions.act_window", "name": self.env._("New estimate"), "res_model": "sale.order",
                    "views": [(self.env.ref("swd_contract.sale_order_view_form_swd_estimate").id, "form")], "target": "current",
                    "context": {"default_x_is_estimate": True}}
        return self.env["ir.actions.act_window"]._for_xml_id(actions[kind])
