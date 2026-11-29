# -*- coding: utf-8 -*-
{
    'name': 'ESY SaaS',
    'version': '19.0.1.0.5',
    'category': 'Services/SaaS',
    'summary': 'SaaS core for Odoo.Esy: plans, clients, subscriptions, provisioning of one database per client, trial expiry and plan enforcement.',
    'description': """
ESY SaaS — the SaaS core of Odoo.Esy (Odoo 19 Community)
=========================================================

Master database runs this module. Every client gets their OWN separate
Odoo database (one DB per client). Multi-company is for branches inside
ONE client, NOT multi-tenancy.

What it provides:
- SaaS Plan: a fully editable record (name, price, currency, trial
  days, max users, storage limit, allowed modules). The owner defines
  the plans from the UI (SaaS -> Plans); nothing about a plan — price,
  trial days, max users or module list — is hardcoded in Python. The
  three plans in the data file are only initial default values that
  the owner can edit, add to or delete at any time.
- SaaS Client: company, subdomain (slug), contact, plan, lifecycle
  state (trial / active / suspended / expired / cancelled), database
  name (esy_<subdomain>) and URL.
- SaaS Subscription: client, plan, state, dates, auto-renew and
  payment state (invoicing itself lives in esy_saas_billing).
- Provisioning (idempotent): creates the client database with
  odoo.service.db.exp_create_database, installs the modules allowed
  by the plan with the Odoo CLI, configures the new database (company
  name, admin language) through the registry pattern. The generated
  admin password is shown ONCE in a wizard and is never stored in the
  database (it is passed only in the action context for display).
- Lifecycle: suspend/reactivate toggle ``active`` on all non-admin
  users in the client database (admin user id 2 excluded). Cancel
  never deletes a database; deleting a database needs a separate
  explicit confirmation and only works on a cancelled client.
- Crons: trial expiry (daily) and plan enforcement (daily, reports
  violations, never auto-suspends).
- Settings: master password (from ir.config_parameter only, never
  hardcoded), base domain, Odoo binary/config paths, backup directory
  and grace days.

No Odoo core changes. No secrets in code.
""",
    'author': 'Odoo.Esy',
    'website': 'https://odoo.esy',
    'license': 'LGPL-3',
    'depends': ['base', 'web', 'mail', 'account'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/plan_data.xml',
        'data/cron_data.xml',
        'views/plan_views.xml',
        'views/wizard_views.xml',
        'views/client_views.xml',
        'views/subscription_views.xml',
        'views/settings_views.xml',
        'views/menus.xml',
    ],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
    'post_init_hook': 'post_init_hook',
}
