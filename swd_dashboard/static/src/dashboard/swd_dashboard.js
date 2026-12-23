import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { deserializeDate, formatDate } from "@web/core/l10n/dates";
import { _t } from "@web/core/l10n/translation";
import { PaneBar } from "../pane_bar/pane_bar";

/**
 * Consola de oficina: cifras consolidadas, lo que necesita atención y los proyectos abiertos.
 * Todas las cifras vienen del servidor (`swd_dashboard_data`), por eso coinciden con el portal y los reportes.
 */
export class SwdDashboard extends Component {
    static template = "swd_dashboard.Dashboard";
    static components = { PaneBar };
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ data: null });
        onWillStart(() => this.load());
    }

    async load() {
        this.state.data = await this.orm.call("project.project", "swd_dashboard_data", []);
    }

    get cutoff() {
        return formatDate(deserializeDate(this.state.data.cutoff));
    }

    money(amount) {
        const currency = this.state.data.currency;
        const value = (amount || 0).toLocaleString("en-US", {
            minimumFractionDigits: currency.digits,
            maximumFractionDigits: currency.digits,
        });
        return currency.position === "before" ? `${currency.symbol}${value}` : `${value} ${currency.symbol}`;
    }

    openProject(projectId) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "project.project",
            res_id: projectId,
            views: [[this.state.data.project_view_id, "form"]],
        });
    }

    async openAlert(kind) {
        this.action.doAction(await this.orm.call("project.project", "swd_alert_action", [kind]));
    }

    async quick(kind) {
        const action = await this.orm.call("project.project", "swd_quick_action", [kind]);
        await this.action.doAction(action, { onClose: () => this.load() });
    }

    get quickActions() {
        const actions = [
            { kind: "client", label: _t("New client") },
            { kind: "change_order", label: _t("New change order") },
            { kind: "opening", label: _t("Add product") },
            { kind: "payment", label: _t("Record payment") },
        ];
        return actions.filter((action) => this.state.data.allowed.includes(action.kind));
    }

    /** Lo contratado se reparte en cobrado, facturado y por facturar: las tres partes suman el total. */
    get account() {
        const totals = this.state.data.totals;
        const share = (value) => (totals.current ? Math.max(0, Math.min((value / totals.current) * 100, 100)) : 0).toFixed(2);
        const overdue = totals.overdue ? _t("%s past due", this.money(totals.overdue)) : _t("Nothing past due");
        const parts = [
            { key: "paid", label: _t("Collected"), value: totals.applied, hint: _t("Confirmed payments applied") },
            { key: "due", label: _t("Open invoices"), value: totals.invoice_balance, hint: overdue, alert: Boolean(totals.overdue) },
            {
                key: "rest", label: _t("Not yet invoiced"), value: totals.contract_balance - totals.invoice_balance,
                hint: _t("Not necessarily due today"),
            },
        ];
        return parts.map((part) => ({ ...part, width: share(part.value) }));
    }
}

registry.category("actions").add("swd_dashboard", SwdDashboard);
