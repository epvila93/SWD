from odoo import Command, api, fields, models
from odoo.exceptions import UserError

RATINGS = [("5", "★★★★★"), ("4", "★★★★"), ("3", "★★★"), ("2", "★★"), ("1", "★")]
REVIEW_FIELDS = {"x_review_rating", "x_review_text", "x_review_public", "x_review_partner_id", "x_review_date"}
FINISHED = ("substantially_complete", "completed")


class ProjectProject(models.Model):
    _inherit = "project.project"

    x_review_rating = fields.Selection(RATINGS, string="Rating", readonly=True, copy=False)
    x_review_text = fields.Text(string="Client review", readonly=True, copy=False)
    x_review_public = fields.Boolean(string="Client allows showing it", readonly=True, copy=False)
    x_review_partner_id = fields.Many2one("res.partner", string="Reviewed by", readonly=True, copy=False)
    x_review_date = fields.Date(string="Reviewed on", readonly=True, copy=False)
    x_gallery_ids = fields.One2many("swd.gallery.work", "x_project_id", string="Gallery")

    @api.model_create_multi
    def create(self, vals_list):
        self._swd_check_review_author(vals_list)
        return super().create(vals_list)

    def write(self, vals):
        self._swd_check_review_author([vals])
        return super().write(vals)

    def _swd_check_review_author(self, vals_list):
        """Una reseña solo vale si es del cliente: la escribe él desde su portal, nunca la oficina."""
        if not self.env.su and any(REVIEW_FIELDS & set(vals) for vals in vals_list):
            raise UserError(self.env._("Only the client can write or change a review, from the portal."))

    def _swd_can_review(self):
        self.ensure_one()
        return self.x_physical_status in FINISHED

    def _swd_save_review(self, partner, rating, text, public):
        self.ensure_one()
        self.sudo().write({
            "x_review_rating": rating, "x_review_text": text, "x_review_public": public,
            "x_review_partner_id": partner.id, "x_review_date": fields.Date.context_today(self),
        })
        self.sudo().with_context(mail_create_nosubscribe=True).message_post(
            body=self.env._("Client review: %(stars)s of 5. %(text)s", stars=rating, text=text),
            author_id=partner.id, message_type="comment", subtype_xmlid="mail.mt_comment",
        )

    def action_swd_gallery(self):
        """Prepara la ficha de la galería con las fotos de la obra; nada se publica hasta revisarla."""
        self.ensure_one()
        work = self.x_gallery_ids[:1] or self.env["swd.gallery.work"].create(self._swd_gallery_vals())
        return {"type": "ir.actions.act_window", "res_model": work._name, "res_id": work.id, "views": [(False, "form")]}

    def _swd_gallery_vals(self):
        photos = self.x_document_ids.filtered(lambda doc: doc.x_swd_doc_type == "photo" and doc.x_swd_published)
        return {
            "x_name": dict(self._fields["x_project_type"]._description_selection(self.env)).get(self.x_project_type) or self.name,
            "x_city": self.x_property_id.x_city, "x_project_type": self.x_project_type, "x_project_id": self.id,
            "x_year": str((self.x_target_date or fields.Date.context_today(self)).year),
            "x_photo_ids": [Command.set(photos.ids)], "x_company_id": (self.company_id or self.env.company).id,
        }
