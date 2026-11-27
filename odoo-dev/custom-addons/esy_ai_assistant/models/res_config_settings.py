# -*- coding: utf-8 -*-
from odoo import _, fields, models
from odoo.exceptions import UserError

from ..services.gemini_client import DEFAULT_MODEL, GeminiClient


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    esy_ai_assistant_api_key = fields.Char(
        string="Gemini API Key",
        config_parameter="esy_ai_assistant.gemini_api_key",
        help="Free API key from Google AI Studio (https://aistudio.google.com). "
        "It is stored in the system parameters and is never shown in the chat.",
    )
    esy_ai_assistant_model = fields.Char(
        string="Gemini Model",
        config_parameter="esy_ai_assistant.gemini_model",
        default=DEFAULT_MODEL,
        help="Gemini model name, e.g. gemini-3-flash-preview.",
    )

    def action_esy_ai_assistant_test_connection(self):
        """Call Gemini with a tiny prompt and report success / failure."""
        self.ensure_one()
        api_key = (self.esy_ai_assistant_api_key or "").strip()
        model = (self.esy_ai_assistant_model or DEFAULT_MODEL).strip()
        if not api_key:
            raise UserError(_("Please enter the Gemini API key first."))
        client = GeminiClient(api_key=api_key, model=model)
        ok, message = client.test_connection()
        if not ok:
            raise UserError(_("Connection test failed: %s") % message)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("AI Assistant"),
                "message": _("Connection to Gemini works."),
                "type": "success",
                "sticky": False,
            },
        }
