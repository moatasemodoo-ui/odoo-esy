# -*- coding: utf-8 -*-
"""SaaS Plan (esy.saas.plan).

A plan is a FULLY EDITABLE RECORD owned by the SaaS admin: name, price,
currency, trial days, max users, storage limit and allowed modules are
all edited from SaaS -> Plans in the UI. Nothing about a plan is
hardcoded in Python — provisioning, trials and enforcement always read
the values from the plan record. The three plans shipped in
data/plan_data.xml are only initial default values.
"""
from odoo import api, fields, models


class EsySaasPlan(models.Model):
    _name = 'esy.saas.plan'
    _description = 'SaaS Plan'
    _order = 'price_monthly, name'

    name = fields.Char(string='Plan Name', required=True)
    code = fields.Char(
        string='Code',
        help='Short technical code, e.g. basic / standard / premium. '
             'Used only to recognise the shipped default plans.',
    )
    price_monthly = fields.Monetary(
        string='Monthly Price', currency_field='currency_id', default=0.0,
        help='Monthly subscription price. This is only the initial value: '
             'the owner can change it at any time from SaaS -> Plans.',
    )
    currency_id = fields.Many2one(
        'res.currency', string='Currency', required=True,
        default=lambda self: self._default_currency_id(),
        help='Currency of the monthly price.',
    )
    trial_days = fields.Integer(
        string='Trial Days', default=14,
        help='How many days a new subscription stays in trial. '
             '0 means no trial.',
    )
    max_users = fields.Integer(
        string='Max Users', default=0,
        help='Maximum number of active users in the client database. '
             '0 means unlimited.',
    )
    storage_limit_gb = fields.Float(
        string='Storage Limit (GB)', default=0.0,
        help='Storage limit in gigabytes. 0 means unlimited.',
    )
    allowed_module_ids = fields.Many2many(
        'ir.module.module', string='Allowed Modules',
        help='Modules this plan allows. Provisioning installs exactly '
             'these modules in the client database. If empty, no extra '
             'modules are installed (the client database still works '
             'with the Odoo core).',
    )
    active = fields.Boolean(string='Active', default=True)
    description = fields.Text(string='Description')

    @api.model
    def _default_currency_id(self):
        """Default currency: SAR when it exists, else the company currency."""
        sar = self.env['res.currency'].search([('name', '=', 'SAR')], limit=1)
        if sar:
            return sar.id
        return self.env.company.currency_id.id

    _check_price = models.Constraint(
        'CHECK(price_monthly >= 0)',
        'The monthly price cannot be negative.',
    )
    # The code is the key the post_init_hook uses to recognise the
    # shipped default plans; duplicates would make the hook fill only
    # the first match, so it must be unique. (NULL codes are fine:
    # Postgres UNIQUE allows several NULLs, so a plan without a code
    # is unaffected.)
    _unique_code = models.Constraint(
        'UNIQUE(code)',
        'The plan code must be unique.',
    )
    _check_trial_days = models.Constraint(
        'CHECK(trial_days >= 0)',
        'The trial days cannot be negative.',
    )
    _check_max_users = models.Constraint(
        'CHECK(max_users >= 0)',
        'The maximum number of users cannot be negative.',
    )
    _check_storage_limit = models.Constraint(
        'CHECK(storage_limit_gb >= 0)',
        'The storage limit cannot be negative.',
    )
