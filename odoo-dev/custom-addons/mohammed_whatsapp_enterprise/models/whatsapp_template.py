from odoo import models, fields

class WhatsappTemplate(models.Model):
    _name = "mohammed.whatsapp.template"
    _description = "WhatsApp Message Template"
    _order = "sequence, name"

    name = fields.Char(string="Template Name", required=True)
    sequence = fields.Integer(default=10)
    body = fields.Text(string="Message", required=True)
    active = fields.Boolean(default=True)
