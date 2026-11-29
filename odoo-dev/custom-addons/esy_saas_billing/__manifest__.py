# -*- coding: utf-8 -*-
{
    'name': 'ESY SaaS Billing',
    'version': '19.0.1.0.2',
    'category': 'Accounting',
    'summary': 'SaaS billing for Odoo.Esy: monthly invoicing, overdue follow-up and Stripe Checkout + webhooks.',
    'description': """
ESY SaaS Billing
================

Own code written for Odoo.Esy on Odoo 19 Community. Billing layer
on top of ``esy_saas`` (master database only; each client keeps
their own separate database).

What it provides:

* Monthly invoicing: a daily cron creates a DRAFT customer invoice
  (``account.move``, ``out_invoice``) in the master database for
  every active subscription whose ``next_invoice_date`` has come,
  then moves ``next_invoice_date`` one month forward.
* Overdue follow-up: a daily cron marks subscriptions ``overdue``
  when an unpaid invoice is past its due date, and suspends the
  client (via ``esy_saas``) when the delay exceeds the configured
  grace days.
* Stripe: a Checkout Session link per subscription (pay the monthly
  plan price) and a webhook endpoint that marks the subscription
  paid / failed from Stripe events (HMAC-SHA256 signature check).
  Works in test mode by default; keys live only in Settings
  (``ir.config_parameter``), never in code.

IMPORTANT — plans are defined by the owner, not by code:
no price, trial length or plan value is hardcoded anywhere in
this module. Every amount is read from the ``esy.saas.plan``
record (``price_monthly``, ``currency_id``, ``trial_days``).
The owner can add, delete or edit any plan from the UI
(SaaS -> Plans) at any time and billing follows the record.
""",
    'author': 'Odoo.Esy',
    'website': 'https://odoo.esy',
    'license': 'LGPL-3',
    'depends': ['esy_saas', 'account'],
    'data': [
        'security/ir.model.access.csv',
        'data/cron.xml',
        # res_config_settings_views.xml MUST come before
        # subscription_views.xml: the subscription form has a button
        # that opens action_esy_saas_billing_settings, and Odoo loads
        # the files top to bottom, so the action must exist first.
        'views/res_config_settings_views.xml',
        'views/subscription_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
