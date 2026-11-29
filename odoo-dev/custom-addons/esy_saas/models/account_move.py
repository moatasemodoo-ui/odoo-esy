# -*- coding: utf-8 -*-
"""Link from an invoice back to its SaaS subscription.

Defined here (not in the billing module) so that
``esy.saas.subscription.invoice_ids`` has its inverse field even when
only esy_saas is installed. The billing module reuses this field to
create and post the invoices.
"""
from odoo import fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    esy_saas_subscription_id = fields.Many2one(
        'esy.saas.subscription', string='SaaS Subscription',
        ondelete='set null', index=True,
        help='Subscription this invoice belongs to (SaaS billing).',
    )
