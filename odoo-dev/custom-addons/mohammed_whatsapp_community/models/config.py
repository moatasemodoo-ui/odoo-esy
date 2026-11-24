import secrets
from urllib.parse import urlparse

import requests

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError


class MwcWhatsAppConfig(models.Model):
    _name = "mwc.whatsapp.config"
    _description = "Mohammed WhatsApp Configuration"

    name = fields.Char(default="Meta Embedded Signup", required=True)
    meta_app_id = fields.Char(string="Meta App ID", groups="base.group_system")
    meta_app_secret = fields.Char(string="Meta App Secret", groups="base.group_system")
    embedded_signup_config_id = fields.Char(
        string="Embedded Signup Configuration ID", groups="base.group_system"
    )
    partner_solution_id = fields.Char(
        string="Partner Solution ID", groups="base.group_system"
    )
    graph_api_version = fields.Char(
        string="Graph API Version", default="v26.0", required=True,
        groups="base.group_system"
    )
    active = fields.Boolean(default=True)
    connect_button = fields.Boolean(default=False, readonly=True)

    @api.model
    def get_singleton(self):
        config = self.sudo().search([], limit=1)
        if not config:
            config = self.sudo().create({"name": "Meta Embedded Signup"})
        return config

    @api.model
    def get_embedded_signup_settings(self):
        if not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Only an Odoo administrator can connect a WhatsApp account."))
        config = self.sudo().get_singleton()
        if not config.meta_app_id or not config.embedded_signup_config_id:
            raise UserError(_("The product owner must configure Meta App ID and Embedded Signup Configuration ID first."))
        return {
            "app_id": config.meta_app_id,
            "config_id": config.embedded_signup_config_id,
            "solution_id": config.partner_solution_id or False,
            "graph_api_version": config.graph_api_version or "v26.0",
        }

    @api.model
    def complete_embedded_signup(self, code, waba_id, phone_number_id):
        if not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Only an Odoo administrator can complete WhatsApp account setup."))

        code = str(code or "").strip()
        waba_id = str(waba_id or "").strip()
        phone_number_id = str(phone_number_id or "").strip()
        if not code or not waba_id or not phone_number_id:
            raise UserError(_("Meta did not return the authorization code, WhatsApp Business Account ID, and Phone Number ID."))

        config = self.sudo().get_singleton()
        if not config.meta_app_id or not config.meta_app_secret:
            raise UserError(_("The Meta App ID and App Secret have not been configured by the product provider."))

        version = (config.graph_api_version or "v26.0").strip()
        if not version.startswith("v"):
            version = "v" + version
        graph_base = "https://graph.facebook.com/%s" % version

        try:
            exchange = requests.get(
                "%s/oauth/access_token" % graph_base,
                params={
                    "client_id": config.meta_app_id,
                    "client_secret": config.meta_app_secret,
                    "code": code,
                },
                timeout=30,
            )
            exchange_data = exchange.json() if exchange.content else {}
            if not exchange.ok or not exchange_data.get("access_token"):
                detail = exchange_data.get("error", {}).get("message", "Authorization code exchange failed.")
                raise UserError(_("Meta could not exchange the signup code: %s") % detail)
            access_token = exchange_data["access_token"]

            phone_response = requests.get(
                "%s/%s" % (graph_base, phone_number_id),
                params={"fields": "display_phone_number,verified_name"},
                headers={"Authorization": "Bearer %s" % access_token},
                timeout=30,
            )
            phone_data = phone_response.json() if phone_response.content else {}
            if not phone_response.ok:
                detail = phone_data.get("error", {}).get("message", "Could not verify the selected phone number.")
                raise UserError(_("Meta could not verify the selected number: %s") % detail)

            base_url = self.env["ir.config_parameter"].sudo().get_param("web.base.url", "").rstrip("/")
            parsed = urlparse(base_url)
            if parsed.scheme != "https" or not parsed.netloc or parsed.hostname in ("localhost", "127.0.0.1"):
                raise UserError(_("Odoo must have a public HTTPS address before WhatsApp webhooks can be connected."))

            verify_token = secrets.token_urlsafe(32)
            callback_url = base_url + "/mwc/whatsapp/webhook"

            Account = self.env["mwc.whatsapp.account"].sudo()
            account = Account.search([("phone_number_id", "=", phone_number_id)], limit=1)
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
                "company_id": self.env.company.id,
            }
            if account:
                account.write(values)
            else:
                account = Account.create(values)

            subscribe = requests.post(
                "%s/%s/subscribed_apps" % (graph_base, waba_id),
                headers={"Authorization": "Bearer %s" % access_token},
                json={
                    "override_callback_uri": callback_url,
                    "verify_token": verify_token,
                },
                timeout=30,
            )
            subscribe_data = subscribe.json() if subscribe.content else {}
            if not subscribe.ok or not subscribe_data.get("success"):
                detail = subscribe_data.get("error", {}).get("message", "Could not subscribe this WhatsApp account to webhooks.")
                account.write({"state": "error", "last_error": detail})
                raise UserError(_("WhatsApp account was found but webhook subscription failed: %s") % detail)

            account.write({
                "state": "connected",
                "last_error": False,
                "last_connection_check": fields.Datetime.now(),
            })
            return {
                "success": True,
                "phone_number": phone_data.get("display_phone_number") or "",
                "account_id": account.id,
            }
        except requests.RequestException as exc:
            raise UserError(_("Could not reach Meta: %s") % str(exc))

    def action_open_webhook_info(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Webhook information"),
            "res_model": "mwc.whatsapp.config",
            "view_mode": "form",
            "res_id": self.id,
            "target": "current",
        }
