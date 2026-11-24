from odoo import api, fields, models, _
from odoo.exceptions import UserError


class MwcWhatsAppConversation(models.Model):
    _name = "mwc.whatsapp.conversation"
    _description = "WhatsApp Conversation"
    _order = "last_message_date desc, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    account_id = fields.Many2one("mwc.whatsapp.account", required=True, index=True, ondelete="cascade")
    company_id = fields.Many2one(related="account_id.company_id", store=True, index=True)
    partner_id = fields.Many2one("res.partner", string="Contact", index=True)
    wa_contact_id = fields.Char(string="WhatsApp contact ID", required=True, index=True)
    contact_name = fields.Char(string="WhatsApp profile name")
    phone = fields.Char(string="Phone number")
    assigned_user_id = fields.Many2one("res.users", string="Assigned to")
    message_ids = fields.One2many("mwc.whatsapp.message", "conversation_id")
    last_message = fields.Text()
    last_message_date = fields.Datetime(index=True)
    last_customer_message_at = fields.Datetime(index=True)
    unread_count = fields.Integer(default=0)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("account_contact_unique", "unique(account_id, wa_contact_id)", "A conversation already exists for this WhatsApp contact."),
    ]

    @api.depends("contact_name", "partner_id.name", "phone")
    def _compute_name(self):
        for record in self:
            record.name = record.contact_name or record.partner_id.name or record.phone or record.wa_contact_id

    def action_mark_read(self):
        self.write({"unread_count": 0})
        return True

    def action_send_text(self, body):
        self.ensure_one()
        body = (body or "").strip()
        if not body:
            raise UserError(_("Write a message first."))
        if not self.account_id or self.account_id.state != "connected":
            raise UserError(_("The WhatsApp account is not connected."))
        if not self.last_customer_message_at:
            raise UserError(_("No customer-initiated conversation window is available. Use an approved WhatsApp template."))
        age = fields.Datetime.now() - self.last_customer_message_at
        if age.total_seconds() > 24 * 60 * 60:
            raise UserError(_("The 24-hour customer service window has ended. Send an approved template instead."))
        result = self.account_id._graph_request(
            "POST", "%s/messages" % self.account_id.phone_number_id,
            payload={
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": self.wa_contact_id,
                "type": "text",
                "text": {"preview_url": False, "body": body},
            }
        )
        meta_id = (result.get("messages") or [{}])[0].get("id")
        self.env["mwc.whatsapp.message"].sudo().create({
            "account_id": self.account_id.id,
            "conversation_id": self.id,
            "partner_id": self.partner_id.id,
            "meta_message_id": meta_id,
            "direction": "outgoing",
            "message_type": "text",
            "body": body,
            "status": "sent",
        })
        self.write({"last_message": body, "last_message_date": fields.Datetime.now()})
        return {"success": True, "message_id": meta_id}
