from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.swd_base.models.project_project import PROJECT_TYPES

IMAGE_MIMETYPES = ("image/png", "image/jpeg", "image/webp")


class SwdGalleryWork(models.Model):
    """Trabajo terminado que se enseña a futuros clientes dentro del estimado.

    La ficha no guarda dirección ni nombre del cliente, y no se publica sin fotos
    ni sin confirmar que el dueño autorizó enseñar su casa.
    """

    _name = "swd.gallery.work"
    _description = "Completed Project (Gallery)"
    _order = "x_sequence, x_year desc, id desc"
    _rec_name = "x_name"

    x_name = fields.Char(string="Title", required=True, translate=True)
    x_city = fields.Char(string="City", help="City only: the client's address is never shown.")
    x_year = fields.Char(string="Year", size=4)
    x_project_type = fields.Selection(PROJECT_TYPES, string="Type of work", default="supply_install")
    x_description = fields.Text(string="What was done", translate=True)
    x_photo_ids = fields.Many2many("ir.attachment", "swd_gallery_photo_rel", "work_id", "attachment_id", string="Photos")
    x_cover = fields.Binary(compute="_compute_x_cover", string="Cover photo")
    x_photo_count = fields.Integer(compute="_compute_x_photo_count", string="Photo count")
    x_client_ok = fields.Boolean(string="The owner agreed to show this work")
    x_published = fields.Boolean(string="Published", readonly=True, copy=False, index=True)
    x_sequence = fields.Integer(string="Sequence", default=10)
    x_project_id = fields.Many2one("project.project", string="Project", domain=[("x_is_swd", "=", True)], ondelete="set null")
    x_company_id = fields.Many2one("res.company", string="Company", required=True, default=lambda self: self.env.company)

    @api.depends("x_photo_ids")
    def _compute_x_photo_count(self):
        for work in self:
            work.x_photo_count = len(work.x_photo_ids)

    @api.depends("x_photo_ids")
    def _compute_x_cover(self):
        for work in self:
            work.x_cover = work._swd_photos()[:1].datas

    @api.constrains("x_published", "x_photo_ids", "x_client_ok")
    def _check_publishable(self):
        for work in self.filtered("x_published"):
            if not work.x_client_ok:
                raise UserError(self.env._("Confirm that the owner agreed to show this work before publishing it."))
            if not work._swd_photos():
                raise UserError(self.env._("Add at least one photo (JPG or PNG) before publishing."))

    def action_publish(self):
        self.write({"x_published": True})

    def action_unpublish(self):
        self.write({"x_published": False})

    def _swd_photos(self):
        """Solo imágenes: un PDF o un SVG nunca sale por la galería."""
        return self.x_photo_ids.filtered(lambda photo: photo.mimetype in IMAGE_MIMETYPES)

    def _swd_review(self):
        """La reseña es la que escribió el cliente en su portal, y solo si aceptó que se muestre."""
        self.ensure_one()
        project = self.x_project_id
        return project if project.x_review_public and project.x_review_rating else project.browse()

    @api.model
    def _swd_published(self, company):
        return self.sudo().search([("x_published", "=", True), ("x_company_id", "=", company.id)]).filtered(lambda work: work._swd_photos())
