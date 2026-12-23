import { expect, test } from "@odoo/hoot";
import { mountWithCleanup } from "@web/../tests/web_test_helpers";
import { PaneBar } from "@swd_dashboard/pane_bar/pane_bar";

test("pane bar clamps the value and shows the rounded percentage", async () => {
    await mountWithCleanup(PaneBar, { props: { value: 137.4 } });
    expect(".o_swd_pane i").toHaveStyle({ width: /100/ });
    expect(".o_swd_pane_pct").toHaveText("137%");
});

test("pane bar renders amber variant", async () => {
    await mountWithCleanup(PaneBar, { props: { value: 25, amber: true } });
    expect(".o_swd_pane").toHaveClass("o_swd_pane_amber");
    expect(".o_swd_pane_pct").toHaveText("25%");
});
