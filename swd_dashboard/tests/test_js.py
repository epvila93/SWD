from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "swd", "swd_js")
class TestSwdJs(HttpCase):
    """Run the module's Hoot unit tests (pane bar widget) in a headless browser."""

    def test_pane_bar_unit(self):
        self.browser_js(
            "/web/tests?headless&loglevel=2&timeout=15000&filter=pane%20bar",
            "",
            "",
            login="admin",
            timeout=600,
            success_signal="[HOOT] Test suite succeeded",
            error_checker=lambda message: "[HOOT]" not in message,
        )
