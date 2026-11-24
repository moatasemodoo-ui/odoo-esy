import secrets
import requests
from urllib.parse import urlparse

from odoo import http, _
from odoo.http import request


class MwcWhatsAppSignupController(http.Controller):

    def _is_admin(self):
        return request.env.user.has_group("base.group_system")

    @http.route("/mwc/whatsapp/connect", type="http", auth="user", methods=["GET"], website=False)
    def connect_page(self, **kwargs):
        if not self._is_admin():
            return request.make_response("Forbidden", status=403)
        config = request.env["mwc.whatsapp.config"].sudo().get_singleton()
        return request.render("mohammed_whatsapp_community.meta_signup_page", {
            "meta_app_id": config.meta_app_id or "",
            "config_id": config.embedded_signup_config_id or "",
            "solution_id": config.partner_solution_id or "",
            "graph_version": config.graph_api_version or "v26.0",
            "csrf_token": request.csrf_token(),
        })

    @http.route("/mwc/whatsapp/complete_signup", type="http", auth="user", methods=["POST"], csrf=True)
    def complete_signup(self, **kwargs):
        if not self._is_admin():
            return request.make_json_response({"error": "Administrator access required."}, status=403)
        import json
        payload = json.loads(kwargs.get("payload") or "{}")
        code = str(payload.get("code") or "").strip()
        waba_id = str(payload.get("waba_id") or "").strip()
        phone_number_id = str(payload.get("phone_number_id") or "").strip()
        if not code or not waba_id or not phone_number_id:
            return request.make_json_response({"error": "Meta did not return the required signup values."}, status=400)

        config = request.env["mwc.whatsapp.config"].sudo().get_singleton()
        if not config.meta_app_id or not config.meta_app_secret:
            return request.make_json_response({"error": "Configure Meta App ID and App Secret first."}, status=400)

        version = config.graph_api_version or "v26.0"
        if not version.startswith("v"):
            version = "v" + version
        graph_base = "https://graph.facebook.com/%s" % version

        try:
            exchange = requests.get(
                "https://graph.facebook.com/%s/oauth/access_token" % version,
                params={
                    "client_id": config.meta_app_id,
                    "client_secret": config.meta_app_secret,
                    "code": code,
                }, timeout=30,
            )
            exchange_data = exchange.json()
            if not exchange.ok or not exchange_data.get("access_token"):
                error = exchange_data.get("error", {}).get("message", "Authorization code exchange failed.")
                return request.make_json_response({"error": error}, status=400)
            access_token = exchange_data["access_token"]

            phone_response = requests.get(
                "%s/%s" % (graph_base, phone_number_id),
                params={"fields": "display_phone_number,verified_name"},
                headers={"Authorization": "Bearer %s" % access_token}, timeout=30,
            )
            phone_data = phone_response.json()
            if not phone_response.ok:
                error = phone_data.get("error", {}).get("message", "Could not verify the selected phone number.")
                return request.make_json_response({"error": error}, status=400)

            base_url = request.env["ir.config_parameter"].sudo().get_param("web.base.url", "").rstrip("/")
            parsed = urlparse(base_url)
            if parsed.scheme != "https" or not parsed.netloc or parsed.hostname in ("localhost", "127.0.0.1"):
                return request.make_json_response({
                    "error": "This Odoo database needs a public HTTPS URL before Meta webhooks can be enabled. Set web.base.url to your public domain."
                }, status=400)

            verify_token = secrets.token_urlsafe(32)
            callback_url = base_url + "/mwc/whatsapp/webhook"

            Account = request.env["mwc.whatsapp.account"].sudo()
            existing = Account.search([("phone_number_id", "=", phone_number_id)], limit=1)
            values = {
                "name": phone_data.get("verified_name") or phone_data.get("display_phone_number") or ("WhatsApp " + phone_number_id),
                "waba_id": waba_id,
                "phone_number_id": phone_number_id,
                "display_phone_number": phone_data.get("display_phone_number"),
                "verified_name": phone_data.get("verified_name"),
                "access_token": access_token,
                "webhook_verify_token": verify_token,
                "state": "pending",
                "last_error": False,
            }
            if existing:
                existing.write(values)
                account_record = existing
            else:
                values["company_id"] = request.env.company.id
                account_record = Account.create(values)

            # Store the pending account before subscribing: Meta may verify the
            # callback URL immediately as part of this API operation.
            subscribe = requests.post(
                "%s/%s/subscribed_apps" % (graph_base, waba_id),
                headers={"Authorization": "Bearer %s" % access_token},
                json={
                    "override_callback_uri": callback_url,
                    "verify_token": verify_token,
                }, timeout=30,
            )
            subscribe_data = subscribe.json() if subscribe.content else {}
            if not subscribe.ok or not subscribe_data.get("success"):
                error = subscribe_data.get("error", {}).get("message", "Could not subscribe this WhatsApp account to webhooks.")
                account_record.write({"state": "error", "last_error": error})
                return request.make_json_response({"error": error}, status=400)

            account_record.write({"state": "connected", "last_error": False})

            return request.make_json_response({"error": error}, status=400)

            Account = request.env["mwc.whatsapp.account"].sudo()
            existing = Account.search([("phone_number_id", "=", phone_number_id)], limit=1)
            values = {
                "name": phone_data.get("verified_name") or phone_data.get("display_phone_number") or ("WhatsApp " + phone_number_id),
                "waba_id": waba_id,
                "phone_number_id": phone_number_id,
                "display_phone_number": phone_data.get("display_phone_number"),
                "verified_name": phone_data.get("verified_name"),
                "access_token": access_token,
                "webhook_verify_token": verify_token,
                "state": "connected",
                "last_error": False,
            }
            if existing:
                existing.write(values)
            else:
                values["company_id"] = request.env.company.id
                Account.create(values)

            return request.make_json_response({
                "success": True,
                "phone_number": phone_data.get("display_phone_number") or "",
                "message": "WhatsApp account connected and subscribed to its webhook.",
            })
        except requests.RequestException as exc:
            return request.make_json_response({"error": str(exc)}, status=502)
        except Exception as exc:
            return request.make_json_response({"error": str(exc)}, status=500)
