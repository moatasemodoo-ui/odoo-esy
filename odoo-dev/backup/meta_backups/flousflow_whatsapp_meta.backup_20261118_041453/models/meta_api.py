import json
import mimetypes
import secrets
import urllib.error
import urllib.parse
import urllib.request

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class MetaAPIError(Exception):
    def __init__(self, message, code=None, subcode=None, transient=False):
        super().__init__(message)
        self.code = str(code or "meta_api_error")
        self.subcode = subcode
        self.transient = transient


class FlousflowWhatsappMetaAPI(models.AbstractModel):
    _name = "flousflow.whatsapp.meta.api"
    _description = "FlousFlow WhatsApp Meta Cloud API service"

    def _graph_version(self):
        version = self.env["ir.config_parameter"].sudo().get_param(
            "flousflow_whatsapp_meta.graph_version", "v27.0"
        ).strip()
        if not version.startswith("v") or not version[1:].replace(".", "").isdigit():
            raise UserError(_("Invalid Meta Graph API version. Example: v26.0"))
        return version

    def _graph_request(self, number, method, path, params=None, payload=None, raw_body=None, content_type=None):
        if not number.meta_access_token:
            raise MetaAPIError(_("Meta Access Token is not configured."), "missing_token")
        path = str(path).lstrip("/")
        url = "https://graph.facebook.com/%s/%s" % (self._graph_version(), path)
        if params:
            url += "?" + urllib.parse.urlencode(params)
        headers = {"Authorization": "Bearer %s" % number.meta_access_token}
        data = raw_body
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        elif content_type:
            headers["Content-Type"] = content_type
        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=40) as response:
                content = response.read(5 * 1024 * 1024)
        except urllib.error.HTTPError as exc:
            content = exc.read(1024 * 1024)
            try:
                result = json.loads(content.decode("utf-8", errors="replace"))
            except Exception:
                result = {}
            error = result.get("error", {}) if isinstance(result, dict) else {}
            message = error.get("message") or "Meta Graph API returned HTTP %s" % exc.code
            code = error.get("code") or exc.code
            raise MetaAPIError(
                message, code=code, subcode=error.get("error_subcode"),
                transient=bool(error.get("is_transient")) or exc.code >= 500,
            ) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise MetaAPIError(str(exc), "network_error", transient=True) from exc
        try:
            return json.loads(content.decode("utf-8")) if content else {}
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise MetaAPIError(_("Meta returned an invalid JSON response."), "invalid_response") from exc

    def _upload_media(self, number, attachment):
        raw = attachment.raw or b""
        if not raw and attachment.datas:
            import base64
            raw = base64.b64decode(attachment.datas)
        if not raw:
            raise MetaAPIError(_("The attachment is empty."), "empty_attachment")
        limit = max(1, min(int(number.attachment_limit_mb or 10), 10)) * 1024 * 1024
        if len(raw) > limit:
            raise MetaAPIError(_("Attachment exceeds the configured size limit."), "attachment_too_large")
        mimetype = (attachment.mimetype or mimetypes.guess_type(attachment.name or "")[0] or "application/octet-stream").lower()
        self.env["flousflow.whatsapp.media.policy"].validate(
            attachment.name, mimetype, len(raw), raw[:65536], number.attachment_limit_mb
        )
        boundary = "----OdooMeta" + secrets.token_hex(16)
        chunks = []
        def field(name, value):
            chunks.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (boundary, name, value)).encode())
        field("messaging_product", "whatsapp")
        filename = (attachment.name or "attachment").replace('"', "_").replace("\r", "_").replace("\n", "_")
        chunks.append(("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\nContent-Type: %s\r\n\r\n" % (boundary, filename, mimetype)).encode())
        chunks.append(raw)
        chunks.append(("\r\n--%s--\r\n" % boundary).encode())
        result = self._graph_request(
            number, "POST", "%s/media" % number.meta_phone_number_id,
            raw_body=b"".join(chunks), content_type="multipart/form-data; boundary=%s" % boundary,
        )
        if not result.get("id"):
            raise MetaAPIError(_("Meta did not return a media ID."), "media_upload_failed")
        return result["id"]

    def send_message(self, message):
        number = message.number_id
        if not number.meta_phone_number_id or not number.meta_access_token:
            raise MetaAPIError(_("This WhatsApp number has no Meta Cloud API credentials."), "number_not_configured")
        recipient = "".join(ch for ch in (message.conversation_id.customer_phone_normalized or "") if ch.isdigit())
        if not (7 <= len(recipient) <= 15):
            raise MetaAPIError(_("Customer phone number is invalid."), "invalid_recipient")
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
        }
        # WhatsApp free-form messages are only allowed during the 24-hour
        # customer-service window. This addon does not send approved templates yet.
        last_inbound = message.conversation_id.waiting_since
        if not last_inbound or (fields.Datetime.now() - last_inbound).total_seconds() > 24 * 60 * 60:
            raise MetaAPIError(
                _("The 24-hour customer-service window is closed. An approved Meta template is required; template sending is not included in this connector build."),
                "outside_customer_service_window",
            )
        attachment = message.attachment_id
        if attachment:
            media_id = self._upload_media(number, attachment)
            kind = message.message_type
            if kind not in {"image", "document", "audio"}:
                raise MetaAPIError(_("This attachment type is not supported by the Meta connector."), "unsupported_media")
            if kind == "image":
                payload.update({"type": "image", "image": {"id": media_id}})
            elif kind == "document":
                payload.update({"type": "document", "document": {"id": media_id, "filename": attachment.name or "document"}})
            else:
                if attachment.mimetype == "audio/webm":
                    raise MetaAPIError(_("Meta Cloud API does not accept this WebM audio format."), "unsupported_audio_format")
                payload.update({"type": "audio", "audio": {"id": media_id}})
            if message.body:
                media_key = payload["type"]
                if media_key in {"image", "document"}:
                    payload[media_key]["caption"] = message.body
        else:
            if message.message_type != "text" or not message.body:
                raise MetaAPIError(_("Only text messages can be sent without an attachment in this connector version."), "unsupported_message_type")
            payload.update({"type": "text", "text": {"preview_url": False, "body": message.body}})
        result = self._graph_request(
            number, "POST", "%s/messages" % number.meta_phone_number_id, payload=payload
        )
        messages = result.get("messages") or []
        if not messages or not messages[0].get("id"):
            raise MetaAPIError(_("Meta did not confirm the message ID."), "missing_message_id")
        return messages[0]["id"]


class FlousflowWhatsappMetaOutbox(models.Model):
    _inherit = "flousflow.whatsapp.message"

    @api.model
    def cron_process_meta_outbox(self):
        Number = self.env["flousflow.whatsapp.number"].sudo()
        numbers = Number.search([
            ("active", "=", True),
            ("allow_outbound", "=", True),
            ("meta_connection_state", "=", "connected"),
            ("meta_phone_number_id", "!=", False),
            ("meta_access_token", "!=", False),
        ])
        api_service = self.env["flousflow.whatsapp.meta.api"]
        processed = 0
        for number in numbers:
            messages = self.sudo().claim_outbox(number, limit=20)
            for message in messages:
                try:
                    external_id = api_service.send_message(message)
                    message.mark_sent(external_id)
                except Exception as exc:
                    code = getattr(exc, "code", "meta_send_error")
                    # Retry only transient/network errors automatically. The base
                    # FlousFlow claim_outbox treats a failed row with no next_attempt_at
                    # as immediately retryable, so terminal failures receive a distant
                    # retry time and can be retried manually by an agent/admin.
                    from datetime import timedelta
                    delay = timedelta(minutes=5) if getattr(exc, "transient", False) else timedelta(days=3650)
                    retry_at = fields.Datetime.now() + delay
                    message.mark_failed(str(code), str(exc), retry_at=retry_at)
                processed += 1
        return processed
