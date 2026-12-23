from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "swd")
class TestOpeningDrawing(TransactionCase):
    """El dibujo del portal sale de las medidas y la configuración registradas; nunca se inventa."""

    def _opening(self, **values):
        project = self.env["project.project"].create({"name": "Drawing", "x_is_swd": True})
        return self.env["swd.opening"].create({"x_project_id": project.id, "x_code": "T1", "x_location": "Test", **values})

    def test_size_label_with_fractions(self):
        opening = self._opening(x_size_label='69½" × 109¾"')
        self.assertEqual(opening._swd_size_inches(), (69.5, 109.75))

    def test_verified_size_wins(self):
        opening = self._opening(x_size_label='10" × 10"', x_width_estimated=30, x_height_estimated=40,
                                x_width_verified=31, x_height_verified=41)
        self.assertEqual(opening._swd_size_inches(), (31, 41))

    def test_slider_panels_side_by_side(self):
        drawing = self._opening(x_size_label='144" × 96"', x_configuration="XXO", x_opening_type="slider")._swd_drawing()
        self.assertEqual([bool(p["arrow"]) for p in drawing["panels"]], [True, True, False])
        self.assertEqual(len({p["y"] for p in drawing["panels"]}), 1)

    def test_single_hung_panels_stacked(self):
        drawing = self._opening(x_size_label='36" × 60"', x_configuration="OX")._swd_drawing()
        self.assertEqual(len({p["x"] for p in drawing["panels"]}), 1)

    def test_no_drawing_without_size_or_for_mullions(self):
        self.assertFalse(self._opening()._swd_drawing())
        self.assertFalse(self._opening(x_size_label='108" × 2 5⁄16"')._swd_drawing())
        self.assertFalse(self._opening(x_size_label="to confirm")._swd_drawing())

    def test_text_configuration_is_one_panel(self):
        for text in ("Fixed", "1 LITE", "Right opening (XR)", "Oxford"):
            drawing = self._opening(x_size_label='36" × 36"', x_configuration=text)._swd_drawing()
            self.assertEqual(len(drawing["panels"]), 1, text)
