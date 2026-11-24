import hashlib
import hmac
import json
import re
from datetime import datetime, timezone

from odoo import http
from odoo.http import request


class MwcWhatsAppWebhookController(http.Controller):

    @http.route("/mwc/whatsapp/webhook", type="http", auth="public", methods=["GET"], csrf=False, save_session=False)
    def verify_webhook(self, **kwargs):
        args = request.httprequest.args
        mode = args.get("hub.mode")
        token = args.get("hub.verify_token")
        challenge = args.get("hub.challenge", "")
        account = request.env["mwc.whatsapp.account"].sudo().search([
            ("webhook_verify_token", "=", token), ("state", "in", ["pending", "connected"])
        ], limit=1)
        if mode == "subscribe" and account:
            return request.make_response(str(challenge), headers=[("Content-Type", "text/plain")])
        return request.make_response("Forbidden", status=403)

    @http.route("/mwc/whatsapp/webhook", type="http", auth="public", methods=["POST"], csrf=False, save_session=False)
    def receive_webhook(self, **kwargs):
        raw = request.httprequest.get_data(cache=True) or b""
        config = request.env["mwc.whatsapp.config"].sudo().get_singleton()
        secret = config.meta_app_secret or ""
        signature = request.httprequest.headers.get("X-Hub-Signature-256", "")
        if not secret or not signature.startswith("sha256="):
            return request.make_response("Unauthorized", status=401)
        expected = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            return request.make_response("Invalid signature", status=401)

        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            return request.make_response("Invalid JSON", status=400)

        if payload.get("object") != "whatsapp_business_account":
            return request.make_response("Ignored", status=200)

        Account = request.env["mwc.whatsapp.account"].sudo()
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                metadata = value.get("metadata", {})
                phone_id = str(metadata.get("phone_number_id") or "")
                account = Account.search([("phone_number_id", "=", phone_id), ("state", "in", ["pending", "connected"])], limit=1)
                if not account:
                    continue
                for contact in value.get("contacts", []):
                    profile = contact.get("profile", {})
                    contact_name = profile.get("name")
                    wa_id = str(contact.get("wa_id") or "")
                    if wa_id:
                        conv = request.env["mwc.whatsapp.conversation"].sudo().search([
                            ("account_id", "=", account.id), ("wa_contact_id", "=", wa_id)
                        ], limit=1)
                        if conv and contact_name:
                            conv.contact_name = contact_name
                for item in value.get("messages", []):
                    self._store_incoming(account, item, value.get("contacts", []))
                for status in value.get("statuses", []):
                    self._update_status(account, status)

        return request.make_response("EVENT_RECEIVED", status=200)

    def _normalize_phone(self, value):
        return re.sub(r"\D", "", value or "")

    def _find_partner(self, phone, profile_name=None):
        Partner = request.env["res.partner"].sudo()
        last = phone[-8:]
        candidates = Partner.search(["|", ("mobile", "ilike", last), ("phone", "ilike", last)], limit=100)
        for partner in candidates:
            values = [self._normalize_phone(partner.mobile), self._normalize_phone(partner.phone)]
            if any(value and value == phone for value in values):
                return partner
        return Partner.create({"name": profile_name or phone, "mobile": "+" + phone})

    def _store_incoming(self, account, item, contacts):
        Message = request.env["mwc.whatsapp.message"].sudo()
        meta_id = item.get("id")
        if meta_id and Message.search_count([("meta_message_id", "=", meta_id)]):
            return
        wa_id = str(item.get("from") or "")
        phone = self._normalize_phone(wa_id)
        if not phone:
            return
        profile_name = False
        for contact in contacts:
            if str(contact.get("wa_id") or "") == wa_id:
                profile_name = (contact.get("profile") or {}).get("name")
                break
        partner = self._find_partner(phone, profile_name)
        Conversation = request.env["mwc.whatsapp.conversation"].sudo()
        conversation = Conversation.search([
            ("account_id", "=", account.id), ("wa_contact_id", "=", wa_id)
        ], limit=1)
        if not conversation:
            conversation = Conversation.create({
                "account_id": account.id,
                "partner_id": partner.id,
                "wa_contact_id": wa_id,
                "contact_name": profile_name or partner.name,
                "phone": "+" + phone,
            })
        message_type = item.get("type", "unsupported")
        body = ""
        if message_type == "text":
            body = (item.get("text") or {}).get("body", "")
        elif message_type in ("image", "document", "audio", "video", "sticker"):
            media = item.get(message_type) or {}
            body = media.get("caption") or ("[%s]" % message_type.title())
        elif message_type == "location":
            body = "[Location]"
        else:
            message_type = "unsupported"
            body = "[Unsupported WhatsApp message]"
        try:
            stamp = int(item.get("timestamp") or 0)
            message_date = datetime.fromtimestamp(stamp, tz=timezone.utc).replace(tzinfo=None) if stamp else datetime.utcnow()
        except (ValueError, TypeError, OSError):
            message_date = datetime.utcnow()
        Message.create({
            "account_id": account.id,
            "conversation_id": conversation.id,
            "partner_id": partner.id,
            "meta_message_id": meta_id,
            "direction": "incoming",
            "message_type": message_type,
            "body": body,
            "status": "received",
            "message_date": message_date,
        })
        conversation.write({
            "last_message": body,
            "last_message_date": message_date,
            "last_customer_message_at": message_date,
            "unread_count": conversation.unread_count + 1,
            "partner_id": partner.id,
        })

    def _update_status(self, account, status):
        meta_id = status.get("id")
        state = status.get("status")
        if not meta_id or state not in ("sent", "delivered", "read", "failed"):
            return
        message = request.env["mwc.whatsapp.message"].sudo().search([
            ("account_id", "=", account.id), ("meta_message_id", "=", meta_id)
        ], limit=1)
        if message:
            vals = {"status": state}
            if state == "failed":
                errors = status.get("errors") or []
                vals["error_detail"] = json.dumps(errors, ensure_ascii=False)
            message.write(vals)
