from odoo import api, fields, models, _
from odoo.exceptions import UserError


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

    @api.model
    def get_singleton(self):
        config = self.sudo().search([], limit=1)
        if not config:
            config = self.sudo().create({"name": "Meta Embedded Signup"})
        return config

    def action_open_signup(self):
        self.ensure_one()
        if not self.meta_app_id or not self.embedded_signup_config_id:
            raise UserError(_("Enter Meta App ID and Embedded Signup Configuration ID first."))
        return {
            "type": "ir.actions.act_url",
            "url": "/mwc/whatsapp/connect",
            "target": "self",
        }

    def action_open_webhook_info(self):
        self.ensure_one()
        base_url = self.env["ir.config_parameter"].sudo().get_param("web.base.url", "")
        return {
            "type": "ir.actions.act_window",
            "name": _("Webhook information"),
            "res_model": "mwc.whatsapp.config",
            "view_mode": "form",
            "res_id": self.id,
            "target": "current",
        }
