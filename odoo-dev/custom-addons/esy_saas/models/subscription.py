# -*- coding: utf-8 -*-
"""SaaS Subscription (esy.saas.subscription).

Links a client to a plan for a period. The trial end date comes from
the PLAN record (``plan.trial_days``) — change the plan and new
subscriptions follow it. The paid end date and the invoices are handled
by the esy_saas_billing module.
"""
from datetime import timedelta
import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class EsySaasSubscription(models.Model):
    _name = 'esy.saas.subscription'
    _description = 'SaaS Subscription'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start_date desc'

    client_id = fields.Many2one(
        'esy.saas.client', string='Client', required=True,
        ondelete='cascade', tracking=True,
    )
    plan_id = fields.Many2one(
        'esy.saas.plan', string='Plan', required=True, tracking=True,
    )
    state = fields.Selection([
        ('trial', 'Trial'),
        ('active', 'Active'),
        ('suspended', 'Suspended'),
        ('expired', 'Expired'),
        ('cancelled', 'Cancelled'),
    ], string='State', default='trial', required=True, tracking=True)
    suspended_from_state = fields.Selection([
        ('trial', 'Trial'),
        ('active', 'Active'),
        ('suspended', 'Suspended'),
        ('expired', 'Expired'),
        ('cancelled', 'Cancelled'),
    ], string='State Before Suspension', readonly=True, copy=False,
        help='State the subscription had before it was suspended, so '
             'reactivation restores it (a trial stays a trial) instead '
             'of always becoming active.')
    start_date = fields.Date(
        string='Start Date', default=fields.Date.today, required=True,
    )
    end_date = fields.Date(
        string='End Date',
        help='Trial end = start date + the plan trial days. '
             'For a paid subscription the billing module sets the end '
             'date.',
    )
    auto_renew = fields.Boolean(string='Auto Renew', default=True)
    payment_state = fields.Selection([
        ('unpaid', 'Unpaid'),
        ('paid', 'Paid'),
        ('failed', 'Failed'),
        ('overdue', 'Overdue'),
    ], string='Payment State', default='unpaid', required=True)
    next_invoice_date = fields.Date(string='Next Invoice Date')
    invoice_ids = fields.One2many(
        'account.move', 'esy_saas_subscription_id', string='Invoices',
        help='Invoices of this subscription (the link field on the '
             'invoice is defined here so this module installs on its '
             'own; the billing module creates the invoices).',
    )

    @api.onchange('plan_id', 'start_date', 'state')
    def _onchange_plan_dates(self):
        for sub in self:
            if sub.state == 'trial' and sub.plan_id and sub.start_date:
                sub.end_date = sub.start_date + timedelta(
                    days=sub.plan_id.trial_days)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('end_date') and vals.get('state', 'trial') == 'trial':
                plan = self.env['esy.saas.plan'].browse(
                    vals['plan_id']) if vals.get('plan_id') else False
                start = fields.Date.to_date(vals.get('start_date')) \
                    or fields.Date.today()
                if plan:
                    vals['end_date'] = start + timedelta(
                        days=plan.trial_days)
        return super().create(vals_list)

    @api.model
    def _cron_trial_expiry(self):
        """Daily: expire trials whose end date has passed.

        An expired trial loses access: the client-database users are
        deactivated, like a suspension (a label-only expiry would
        leave the trial fully usable). A trial with no end date never
        expires — no end date means no expiry. One failing
        subscription never aborts the whole cron.
        """
        today = fields.Date.today()
        trials = self.search([
            ('state', '=', 'trial'),
            ('end_date', '<', today),
        ])
        for sub in trials:
            try:
                sub.write({'state': 'expired'})
                client = sub.client_id
                if client:
                    try:
                        client._deactivate_client_users()
                    except Exception as exc:
                        # Log it, but the expiry itself stands: the
                        # subscription is expired even if the database
                        # could not be reached right now.
                        client._log(_(
                            'Trial expired, but users could not be '
                            'deactivated in %s: %s'
                        ) % (client.db_name, exc))
                    # Flip the client to expired when it has no other
                    # live subscription (trial/active); a cancelled
                    # client is left alone.
                    if client.state in ('trial', 'active'):
                        live = client.subscription_ids.filtered(
                            lambda s: s.state in ('trial', 'active'))
                        if not live:
                            client.write({'state': 'expired'})
            except Exception:
                # One bad subscription must not stop the whole cron.
                _logger.exception(
                    "esy_saas: failed to expire trial subscription %s.",
                    sub.id,
                )
        return True
