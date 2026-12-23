from odoo import models
from odoo.tools.json import scriptsafe


class Website(models.Model):
    _inherit = "website"

    def _swd_company(self):
        """Datos públicos de la empresa; el visitante no tiene permiso para leer la ficha completa."""
        return self.company_id.sudo()

    def _swd_works(self):
        return self.env["swd.gallery.work"]._swd_published(self.company_id)

    def _swd_reviews(self, limit=3):
        """Solo reseñas que un cliente escribió en su portal y aceptó mostrar. Sin reseñas no hay sección."""
        works = self._swd_works().filtered(lambda work: work._swd_review().x_review_text)
        return works[:limit]

    def _swd_schema(self):
        """Ficha de negocio local para los buscadores, sin inventar nada: solo lo que está en la empresa."""
        company = self._swd_company()
        address = {"@type": "PostalAddress", "streetAddress": company.street, "addressLocality": company.city,
                   "addressRegion": company.state_id.code, "postalCode": company.zip, "addressCountry": company.country_id.code}
        data = {"@context": "https://schema.org", "@type": "HomeAndConstructionBusiness", "name": company.name,
                "url": self.get_base_url(), "telephone": company.phone, "email": company.email,
                "image": f"{self.get_base_url()}/swd_base/static/src/img/logo.png",
                "address": {key: value for key, value in address.items() if value}, "areaServed": "South Florida"}
        return scriptsafe.dumps({key: value for key, value in data.items() if value})
