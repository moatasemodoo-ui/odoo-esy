# -*- coding: utf-8 -*-
"""SaaS Subscription (esy.saas.subscription).

Links a client to a plan for a period. The trial end date comes from
the PLAN record (``plan.trial_days``) — change the plan and new
subscriptions follow it. The paid end date and the invoices are handled
by the esy_saas_billing module.
"""
from datetime import timedelta

from odoo import api, fields, models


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
        """Daily: expire trials whose end date has passed."""
        today = fields.Date.today()
        trials = self.search([
            ('state', '=', 'trial'),
            ('end_date', '<', today),
        ])
        for sub in trials:
            sub.write({'state': 'expired'})
            if sub.client_id.state == 'trial':
                sub.client_id.write({'state': 'expired'})
