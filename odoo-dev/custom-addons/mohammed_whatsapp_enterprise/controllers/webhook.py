import hmac
import re
import time

from odoo import http
from odoo.http import request


class MohammedWhatsAppWebhook(http.Controller):

    @http.route(
        "/mwe_whatsapp/webhook",
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def whatsapp_webhook(self, **kwargs):
        params = request.env["ir.config_parameter"].sudo()
        expected = params.get_param(
            "mohammed_whatsapp_enterprise.gateway_token"
        )
        supplied = request.httprequest.headers.get(
            "X-WhatsApp-Token", ""
        )

        if not expected or not hmac.compare_digest(expected, supplied):
            return request.make_json_response(
                {"error": "Unauthorized"},
                status=401,
            )

        payload = request.httprequest.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return request.make_json_response(
                {"error": "Invalid payload"},
                status=400,
            )

        from_me = bool(payload.get("fromMe"))
        remote = str(
            (payload.get("to") if from_me else payload.get("from")) or ""
        )

        if "@g.us" in remote or "@broadcast" in remote:
            return request.make_json_response({"ignored": True})

        phone = re.sub(r"\D", "", remote.split("@", 1)[0])
        if len(phone) < 7:
            return request.make_json_response({"ignored": True})

        message_type = str(payload.get("type") or "chat")
        body = str(payload.get("body") or "").strip()

        if not body:
            if message_type == "chat":
                return request.make_json_response({"ignored": True})
            body = "[%s]" % message_type

        external_id = str(payload.get("id") or "").strip()

        Message = request.env["mohammed.whatsapp.message"].sudo()

        if external_id:
            existing = Message.search(
                [("gateway_message_id", "=", external_id)],
                limit=1,
            )
            if existing:
                return request.make_json_response(
                    {"success": True, "duplicate": True}
                )

        Partner = request.env["res.partner"].sudo()
        needle = phone[-8:]

        candidates = Partner.search(
            [
                "|",
                ("mobile", "ilike", needle),
                ("phone", "ilike", needle),
            ],
            limit=300,
        )

        partner = False

        for candidate in candidates:
            numbers = [
                re.sub(r"\D", "", candidate.mobile or ""),
                re.sub(r"\D", "", candidate.phone or ""),
            ]
            for number in numbers:
                if len(number) >= 8 and (
                    number.endswith(needle) or phone.endswith(number[-8:])
                ):
                    partner = candidate
                    break
            if partner:
                break

        if not partner:
            partner = Partner.create({
                "name": phone,
                "mobile": phone,
            })

        Conversation = request.env[
            "mohammed.whatsapp.conversation"
        ].sudo()

        conversation = Conversation.search(
            [
                ("partner_id", "=", partner.id),
                ("active", "=", True),
            ],
            order="write_date desc",
            limit=1,
        )

        if not conversation:
            conversation = Conversation.create({
                "partner_id": partner.id,
            })

        try:
            timestamp = int(payload.get("timestamp") or time.time())
        except (TypeError, ValueError):
            timestamp = int(time.time())

        Message.create({
            "conversation_id": conversation.id,
            "body": body,
            "direction": "out" if from_me else "in",
            "state": "sent" if from_me else "received",
            "gateway_message_id": external_id or False,
            "gateway_timestamp": timestamp,
        })

        return request.make_json_response({
            "success": True,
            "conversation_id": conversation.id,
        })