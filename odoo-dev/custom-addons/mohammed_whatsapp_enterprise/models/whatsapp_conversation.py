from odoo import models, fields, api


class WhatsappConversation(models.Model):
    _name = "mohammed.whatsapp.conversation"
    _description = "WhatsApp Conversation"
    _order = "write_date desc"

    name = fields.Char(compute="_compute_name", store=True)
    partner_id = fields.Many2one(
        "res.partner", string="Customer", required=True, index=True
    )
    phone = fields.Char(string="Phone", compute="_compute_phone", store=True)
    message_ids = fields.One2many(
        "mohammed.whatsapp.message", "conversation_id", string="Messages"
    )
    active = fields.Boolean(default=True)

    @api.depends("partner_id.name")
    def _compute_name(self):
        for record in self:
            record.name = record.partner_id.name or "WhatsApp Conversation"

    @api.depends("partner_id")
    def _compute_phone(self):
        for record in self:
            partner = record.partner_id
            record.phone = (
                getattr(partner, "mobile", False)
                or getattr(partner, "phone", False)
                or False
            )


class WhatsappMessage(models.Model):
    _name = "mohammed.whatsapp.message"
    _description = "WhatsApp Message"
    _order = "create_date desc"

    conversation_id = fields.Many2one(
        "mohammed.whatsapp.conversation",
        required=True,
        ondelete="cascade",
        index=True
    )
    partner_id = fields.Many2one(
        related="conversation_id.partner_id", store=True
    )
    body = fields.Text(string="Message", required=True)
    direction = fields.Selection(
        [("out", "Outgoing"), ("in", "Incoming")],
        default="out",
        required=True
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("sent", "Sent"),
            ("received", "Received"),
            ("failed", "Failed")
        ],
        default="draft",
        required=True
    )
