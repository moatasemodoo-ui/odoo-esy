import requests

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class MwcWhatsAppAccount(models.Model):
    _name = "mwc.whatsapp.account"
    _description = "WhatsApp Business Account Connection"
    _order = "id desc"

    name = fields.Char(required=True)
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company,
        index=True
    )
    waba_id = fields.Char(string="WhatsApp Business Account ID", required=True, index=True)
    phone_number_id = fields.Char(string="Phone Number ID", required=True, index=True)
    display_phone_number = fields.Char(string="Business phone number")
    verified_name = fields.Char(string="Verified business name")
    access_token = fields.Char(
        string="Business access token", groups="base.group_system",
        copy=False
    )
    webhook_verify_token = fields.Char(
        string="Webhook verification token", groups="base.group_system", copy=False
    )
    state = fields.Selection(
        [("pending", "Pending"), ("connected", "Connected"), ("error", "Connection error"), ("disabled", "Disabled")],
        default="connected", required=True
    )
    last_connection_check = fields.Datetime(readonly=True)
    last_error = fields.Text(readonly=True, groups="base.group_system")
    conversation_ids = fields.One2many("mwc.whatsapp.conversation", "account_id")
    conversation_count = fields.Integer(compute="_compute_conversation_count")

    _sql_constraints = [
        ("phone_number_id_unique", "unique(phone_number_id)", "This Phone Number ID is already connected."),
    ]

    @api.depends("conversation_ids")
    def _compute_conversation_count(self):
        for record in self:
            record.conversation_count = len(record.conversation_ids)

    def _graph_version(self):
        config = self.env["mwc.whatsapp.config"].sudo().get_singleton()
        version = (config.graph_api_version or "v26.0").strip()
        if not version.startswith("v"):
            version = "v" + version
        return version

    def _graph_request(self, method, path, params=None, payload=None, timeout=30):
        self.ensure_one()
        account = self.sudo()
        if not account.access_token:
            raise UserError(_("This WhatsApp account has no access token."))
        url = "https://graph.facebook.com/%s/%s" % (
            account._graph_version(), path.lstrip("/")
        )
        headers = {"Authorization": "Bearer %s" % account.access_token}
        try:
            response = requests.request(
                method, url, params=params, json=payload,
                headers=headers, timeout=timeout
            )
            data = response.json() if response.content else {}
        except requests.RequestException as exc:
            raise UserError(_("Could not reach Meta Graph API: %s") % str(exc))
        except ValueError:
            raise UserError(_("Meta returned an unreadable response."))
        if not response.ok or data.get("error"):
            message = data.get("error", {}).get("message") if isinstance(data.get("error"), dict) else False
            raise UserError(message or _("Meta Graph API request failed (HTTP %s).") % response.status_code)
        return data

    def action_test_connection(self):
        for account in self:
            try:
                data = account._graph_request(
                    "GET", account.phone_number_id,
                    params={"fields": "display_phone_number,verified_name"}
                )
                account.write({
                    "display_phone_number": data.get("display_phone_number") or account.display_phone_number,
                    "verified_name": data.get("verified_name") or account.verified_name,
                    "state": "connected",
                    "last_connection_check": fields.Datetime.now(),
                    "last_error": False,
                })
            except Exception as exc:
                account.write({"state": "error", "last_error": str(exc)})
                raise
        return True

    def action_sync_templates(self):
        Template = self.env["mwc.whatsapp.template"].sudo()
        for account in self:
            result = account._graph_request(
                "GET", "%s/message_templates" % account.waba_id,
                params={"fields": "id,name,status,category,language,components", "limit": 100}
            )
            for item in result.get("data", []):
                body = ""
                for component in item.get("components", []):
                    if component.get("type") == "BODY":
                        body = component.get("text", "")
                        break
                existing = Template.search([
                    ("account_id", "=", account.id),
                    ("meta_template_id", "=", str(item.get("id"))),
                ], limit=1)
                vals = {
                    "account_id": account.id,
                    "meta_template_id": str(item.get("id")),
                    "name": item.get("name"),
                    "language": item.get("language"),
                    "category": item.get("category"),
                    "status": item.get("status"),
                    "body_text": body,
                }
                if existing:
                    existing.write(vals)
                else:
                    Template.create(vals)
        return True

    def action_open_conversations(self):
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "mwc_whatsapp.inbox",
            "name": _("WhatsApp Inbox"),
            "context": {"default_account_id": self.id},
        }
