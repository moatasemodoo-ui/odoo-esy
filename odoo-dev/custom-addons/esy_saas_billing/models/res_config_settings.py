# -*- coding: utf-8 -*-
"""Stripe settings (Settings -> SaaS Billing).

Keys live ONLY in ``ir.config_parameter`` via these fields; no key
is ever written in code. Test mode is ON by default: nothing can
accidentally charge a real card until the owner turns it off and
puts live keys in.
"""
import logging

import requests
from odoo import _, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

PARAM_SECRET = "esy_saas_billing.stripe_secret"
PARAM_PUBLISHABLE = "esy_saas_billing.stripe_publishable"
PARAM_WEBHOOK_SECRET = "esy_saas_billing.stripe_webhook_secret"
PARAM_TEST_MODE = "esy_saas_billing.test_mode"


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    esy_saas_billing_stripe_secret = fields.Char(
        string="Stripe Secret Key",
        config_parameter=PARAM_SECRET,
        help="Secret key from the Stripe dashboard (starts with sk_test_ "
        "in test mode, sk_live_ in live mode). Never share it.",
    )
    esy_saas_billing_stripe_publishable = fields.Char(
        string="Stripe Publishable Key",
        config_parameter=PARAM_PUBLISHABLE,
        help="Publishable key from the Stripe dashboard "
        "(starts with pk_test_ in test mode, pk_live_ in live mode).",
    )
    esy_saas_billing_stripe_webhook_secret = fields.Char(
        string="Stripe Webhook Secret",
        config_parameter=PARAM_WEBHOOK_SECRET,
        help="Signing secret of the webhook endpoint in the Stripe "
        "dashboard (starts with whsec_). Used to verify that webhook "
        "calls really come from Stripe.",
    )
    esy_saas_billing_test_mode = fields.Boolean(
        string="Stripe Test Mode",
        config_parameter=PARAM_TEST_MODE,
        default=True,
        help="When on, only test keys (sk_test_ / pk_test_) should be "
        "used and no real money moves.",
    )
    esy_saas_billing_grace_days = fields.Integer(
        string="Grace Days Before Suspension",
        config_parameter="esy_saas_billing.grace_days",
        default=7,
        help="Days after an invoice due date before an overdue "
        "subscription suspends the client.",
    )

    def action_esy_saas_billing_test_stripe(self):
        """Check the secret key against Stripe (read-only balance call)."""
        self.ensure_one()
        secret = (
            self.env["ir.config_parameter"].sudo().get_param(PARAM_SECRET) or ""
        ).strip()
        if not secret:
            raise UserError(
                _("Please enter the Stripe secret key first (test mode).")
            )
        try:
            response = requests.get(
                "https://api.stripe.com/v1/balance",
                auth=(secret, ""),
                timeout=15,
            )
        except requests.RequestException as exc:
            raise UserError(
                _("Could not reach Stripe: %s") % exc
            ) from exc
        if response.status_code == 200:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Stripe"),
                    "message": _("Connection to Stripe works."),
                    "type": "success",
                    "sticky": False,
                },
            }
        raise UserError(
            _("Stripe rejected the key (HTTP %s): %s")
            % (response.status_code, response.text[:300])
        )
