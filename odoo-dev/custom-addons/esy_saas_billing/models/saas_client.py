# -*- coding: utf-8 -*-
"""``esy.saas.client`` billing addition: the master-DB customer partner.

The partner is created on demand (never at client creation) so that
clients created before billing was installed, or clients without an
e-mail, do not get stray partners.
"""
from odoo import fields, models


class SaasClient(models.Model):
    _inherit = "esy.saas.client"

    partner_id = fields.Many2one(
        "res.partner",
        string="Customer (Billing)",
        ondelete="set null",
        help="Customer in the master database used for SaaS invoices. "
        "Created automatically when the first invoice is generated.",
    )

    def _get_or_create_partner(self):
        """Return the billing partner for this client, creating it if needed."""
        self.ensure_one()
        if self.partner_id:
            return self.partner_id
        partner = self.env["res.partner"]
        if self.contact_email:
            # Match only within this company (or company-shared
            # partners): the same e-mail in another company is a
            # different customer and must not be reused here.
            partner = self.env["res.partner"].search(
                [
                    ("email", "=", self.contact_email),
                    ("company_id", "in", [False, self.env.company.id]),
                ],
                limit=1,
            )
        if not partner:
            partner = self.env["res.partner"].create(
                {
                    "name": self.name,
                    "company_type": "company",
                    "email": self.contact_email or False,
                    "phone": self.contact_phone or False,
                }
            )
        self.partner_id = partner
        return partner
