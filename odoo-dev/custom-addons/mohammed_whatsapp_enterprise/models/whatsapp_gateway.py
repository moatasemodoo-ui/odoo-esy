import json
import re
import urllib.request
import urllib.error

from odoo import fields, models, _
from odoo.exceptions import UserError


class WhatsappMessageGateway(models.Model):
    _inherit = "mohammed.whatsapp.message"

    gateway_message_id = fields.Char(
        string="WhatsApp Message ID",
        index=True,
        copy=False,
    )
    gateway_timestamp = fields.Integer(
        string="WhatsApp Timestamp",
        copy=False,
    )


class WhatsappConversationGateway(models.Model):
    _inherit = "mohammed.whatsapp.conversation"

    def send_whatsapp_message(self, body):
        self.ensure_one()

        body = (body or "").strip()
        if not body:
            raise UserError(_("Message cannot be empty."))

        phone = re.sub(r"\D", "", self.phone or "")
        if len(phone) < 7:
            raise UserError(_("The customer phone number is invalid."))

        params = self.env["ir.config_parameter"].sudo()
        token = params.get_param(
            "mohammed_whatsapp_enterprise.gateway_token"
        )
        if not token:
            raise UserError(
                _("Configure the WhatsApp gateway token in System Parameters.")
            )

        payload = json.dumps({
            "phone": phone,
            "message": body,
        }).encode("utf-8")

        req = urllib.request.Request(
            "http://127.0.0.1:3001/send",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "X-API-Key": token,
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                result = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")[:500]
            raise UserError(_("WhatsApp gateway error: %s") % detail)
        except Exception as error:
            raise UserError(_("Cannot reach WhatsApp gateway: %s") % str(error))

        if not result.get("success"):
            raise UserError(_("WhatsApp did not confirm sending the message."))

        external_id = result.get("messageId")

        Message = self.env["mohammed.whatsapp.message"]
        existing = Message.search(
            [("gateway_message_id", "=", external_id)],
            limit=1,
        ) if external_id else Message

        if not existing:
            Message.create({
                "conversation_id": self.id,
                "body": body,
                "direction": "out",
                "state": "sent",
                "gateway_message_id": external_id or False,
            })

        return {"success": True}