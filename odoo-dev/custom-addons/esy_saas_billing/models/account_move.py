# -*- coding: utf-8 -*-
"""Link between a master-DB customer invoice and a SaaS subscription.

The ``invoice_ids`` One2many lives on ``esy.saas.subscription``
(defined in ``esy_saas``); this file adds the inverse Many2one
here, as the design spec requires.
"""
from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    esy_saas_subscription_id = fields.Many2one(
        "esy.saas.subscription",
        string="SaaS Subscription",
        ondelete="set null",
        index=True,
        help="SaaS subscription this invoice was generated for.",
    )
