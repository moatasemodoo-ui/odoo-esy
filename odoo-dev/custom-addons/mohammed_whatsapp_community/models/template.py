from odoo import fields, models


class MwcWhatsAppTemplate(models.Model):
    _name = "mwc.whatsapp.template"
    _description = "WhatsApp Approved Template"
    _order = "name, language"

    account_id = fields.Many2one("mwc.whatsapp.account", required=True, index=True, ondelete="cascade")
    company_id = fields.Many2one(related="account_id.company_id", store=True, index=True)
    meta_template_id = fields.Char(index=True)
    name = fields.Char(required=True, index=True)
    language = fields.Char(required=True)
    category = fields.Char()
    status = fields.Char(index=True)
    body_text = fields.Text()

    _sql_constraints = [
        ("template_account_language_unique", "unique(account_id, name, language)", "This template already exists for this account and language."),
    ]
