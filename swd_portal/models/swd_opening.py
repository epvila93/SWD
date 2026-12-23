import re

from odoo import models

# Píxeles del dibujo por pulgada real: todas las piezas comparten escala para poder compararlas.
DRAWING_SCALE = 0.72
# Por debajo de este lado (pulgadas) la pieza es un perfil o mullion: no hay nada que dibujar.
MIN_DRAWABLE_SIDE = 6.0
MAX_PANELS = 8
FRACTIONS = {"¼": 0.25, "½": 0.5, "¾": 0.75, "⅛": 0.125, "⅜": 0.375, "⅝": 0.625, "⅞": 0.875}
PORTAL_STAGE = {"installed": "installed", "corrected": "installed", "received": "delivered"}


class SwdOpening(models.Model):
    _inherit = "swd.opening"

    def _swd_portal_stage(self):
        """Etapa que entiende el cliente: instalada, entregada en obra o pendiente."""
        self.ensure_one()
        return PORTAL_STAGE.get(self.x_state, "pending")

    @staticmethod
    def _swd_parse_side(text):
        match = re.match(r"\s*(\d+(?:\.\d+)?)\s*([¼½¾⅛⅜⅝⅞])?", text or "")
        return float(match[1]) + FRACTIONS.get(match[2], 0.0) if match else 0.0

    def _swd_size_inches(self):
        """Medida verificada; si falta, la estimada; si tampoco hay, la escrita en la etiqueta."""
        self.ensure_one()
        width = self.x_width_verified or self.x_width_estimated
        height = self.x_height_verified or self.x_height_estimated
        if width and height:
            return width, height
        sides = re.split(r"[×xX]", self.x_size_label or "", maxsplit=1)
        return tuple(self._swd_parse_side(side) for side in sides) if len(sides) == 2 else (0.0, 0.0)

    def _swd_panels(self):
        """Letras de la configuración (X abre, O fija); sin ellas, un solo paño."""
        letters = re.match(r"[XO]+(?![A-Z])", (self.x_configuration or "").upper())
        return letters[0][:MAX_PANELS] if letters else ""

    def _swd_drawing(self):
        """Geometría del dibujo a escala, o False si no hay medidas con las que dibujar."""
        width, height = self._swd_size_inches()
        if min(width, height) < MIN_DRAWABLE_SIDE:
            return False
        width, height = round(width * DRAWING_SCALE, 1), round(height * DRAWING_SCALE, 1)
        panels = self._swd_panels() or "-"
        # En una ventana alta (single hung) las hojas van una sobre otra; en una corrediza, lado a lado.
        stacked = self.x_opening_type == "window" and height > width
        step = (height if stacked else width) / len(panels)
        return {
            "width": width,
            "height": height,
            "panels": [self._swd_panel(kind, index * step, step, (width, height), stacked) for index, kind in enumerate(panels)],
        }

    @staticmethod
    def _swd_panel(kind, offset, step, size, stacked):
        width, height = size
        x, y, w, h = (0, offset, width, step) if stacked else (offset, 0, step, height)
        cx, cy = x + w / 2, y + h / 2
        arrow = f"M{cx:.1f} {cy + 5:.1f}v-10m-3 3l3-3 3 3" if stacked else f"M{cx - 5:.1f} {cy:.1f}h10m-3-3l3 3-3 3"
        return {"x": round(x, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1), "arrow": arrow if kind == "X" else ""}
