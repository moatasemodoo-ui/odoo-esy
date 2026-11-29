# -*- coding: utf-8 -*-
"""Processed Stripe webhook events (esy.saas.stripe.event).

Stripe redelivers a webhook when it does not get a fast 200, so the
same event can arrive twice. This model records the id of every event
that was fully processed; a redelivery with an already-recorded id is
skipped instead of applied twice. The record is created only AFTER
the event was applied successfully, so a failed processing is still
retryable. No views, no menu: internal bookkeeping only.
"""
from odoo import fields, models


class EsySaasStripeEvent(models.Model):
    _name = 'esy.saas.stripe.event'
    _description = 'SaaS Stripe Webhook Event'
    _order = 'received_at desc'

    event_id = fields.Char(string='Stripe Event ID', required=True, readonly=True)
    event_type = fields.Char(string='Event Type', readonly=True)
    received_at = fields.Datetime(
        string='Received At', default=fields.Datetime.now, required=True,
        readonly=True,
    )

    _unique_event_id = models.Constraint(
        'UNIQUE(event_id)',
        'This Stripe event was already recorded.',
    )
