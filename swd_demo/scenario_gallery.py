"""Trabajos terminados de ejemplo para la galería: dibujos, no fotos de casas reales."""
import base64
import io

from PIL import Image, ImageDraw

from odoo import Command

GLASS, FRAME = (128, 178, 196), (38, 50, 56)
WORKS = [
    ("Impact sliding doors facing the pool", "Jupiter", "2026", "supply_install",
     "Two sliding doors and four fixed windows with impact glass. Old frames removed and openings waterproofed.",
     [("sliders", (236, 226, 208)), ("windows", (236, 226, 208))]),
    ("Whole-house impact windows", "Palm Beach Gardens", "2025", "supply_install",
     "Fourteen impact windows and the front door, replaced in one week with the family living at home.",
     [("windows", (214, 224, 226)), ("door", (214, 224, 226))]),
    ("Balcony door repair in a condo", "Palm Shores", "2026", "repair",
     "Door resealed and sill pan replaced to stop a water leak.", [("door", (229, 211, 196))]),
]


def build(env, project, owner):
    """El primer trabajo enlaza con una obra terminada para enseñar la reseña de su cliente."""
    for sequence, (name, city, year, kind, text, photos) in enumerate(WORKS):
        files = env["ir.attachment"].create([
            {"name": f"demo-{style}.png", "datas": base64.b64encode(house_png(style, wall)), "mimetype": "image/png"}
            for style, wall in photos])
        env["swd.gallery.work"].create({
            "x_name": name, "x_city": city, "x_year": year, "x_project_type": kind, "x_description": text,
            "x_photo_ids": [Command.set(files.ids)], "x_client_ok": True, "x_sequence": sequence,
        }).action_publish()
    last = env["swd.gallery.work"].search([("x_name", "=", WORKS[-1][0])], limit=1)
    last.x_project_id = project
    project._swd_save_review(owner, "5", "Demo review: they called before every visit and left the place clean.", True)


def house_png(style, wall):
    image = Image.new("RGB", (960, 720), (190, 219, 232))
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 560, 960, 720], fill=(140, 168, 120))
    draw.rectangle([90, 230, 870, 590], fill=wall)
    draw.polygon([(50, 230), (200, 110), (760, 110), (910, 230)], fill=(120, 92, 80))
    for box in {
        "sliders": [(170, 300, 330, 585), (330, 300, 490, 585), (560, 340, 790, 500)],
        "windows": [(150, 310, 330, 500), (390, 310, 570, 500), (630, 310, 810, 500)],
        "door": [(150, 310, 330, 500), (420, 300, 540, 588), (630, 310, 810, 500)],
    }[style]:
        _pane(draw, box)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _pane(draw, box):
    x0, y0, x1, y1 = box
    draw.rectangle(box, fill=GLASS, outline=FRAME, width=9)
    draw.line([(x0 + 30, y1 - 40), (x1 - 40, y0 + 30)], fill=(196, 222, 231), width=10)
