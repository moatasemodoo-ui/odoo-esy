from odoo import fields, models


class MwcWhatsAppMessage(models.Model):
    _name = "mwc.whatsapp.message"
    _description = "WhatsApp Message"
    _order = "message_date asc, id asc"

    account_id = fields.Many2one("mwc.whatsapp.account", required=True, index=True, ondelete="cascade")
    conversation_id = fields.Many2one("mwc.whatsapp.conversation", required=True, index=True, ondelete="cascade")
    company_id = fields.Many2one(related="conversation_id.company_id", store=True, index=True)
    partner_id = fields.Many2one("res.partner", index=True)
    meta_message_id = fields.Char(index=True, copy=False)
    direction = fields.Selection([("incoming", "Incoming"), ("outgoing", "Outgoing")], required=True)
    message_type = fields.Selection([
        ("text", "Text"), ("image", "Image"), ("document", "Document"),
        ("audio", "Audio"), ("video", "Video"), ("sticker", "Sticker"),
        ("location", "Location"), ("unsupported", "Unsupported")
    ], default="text", required=True)
    body = fields.Text()
    status = fields.Selection([
        ("received", "Received"), ("sent", "Sent"), ("delivered", "Delivered"),
        ("read", "Read"), ("failed", "Failed")
    ], default="received", required=True, index=True)
    message_date = fields.Datetime(default=fields.Datetime.now, required=True, index=True)
    error_detail = fields.Text(groups="base.group_system")

    _sql_constraints = [
        ("meta_message_unique", "unique(meta_message_id)", "This Meta message already exists."),
    ]
