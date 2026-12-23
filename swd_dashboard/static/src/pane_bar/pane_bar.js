import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

/** Window-pane progress bar: four mullions, value clamped to 0–100. */
export class PaneBar extends Component {
    static template = "swd_dashboard.PaneBar";
    static props = { value: { type: Number, optional: true }, amber: { type: Boolean, optional: true } };

    get width() {
        return Math.max(0, Math.min(this.props.value || 0, 100)).toFixed(1);
    }

    get label() {
        return `${Math.round(this.props.value || 0)}%`;
    }
}

/** Field widget wrapper so forms and lists can use `widget="swd_pane_bar"` on float fields. */
export class PaneBarField extends Component {
    static template = "swd_dashboard.PaneBarField";
    static components = { PaneBar };
    static props = { ...standardFieldProps };

    get value() {
        return this.props.record.data[this.props.name] || 0;
    }
}

registry.category("fields").add("swd_pane_bar", {
    component: PaneBarField,
    supportedTypes: ["float", "integer"],
});
