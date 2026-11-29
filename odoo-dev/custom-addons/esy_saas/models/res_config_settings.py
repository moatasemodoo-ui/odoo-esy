# -*- coding: utf-8 -*-
"""SaaS settings (res.config.settings).

All values are stored in ir.config_parameter and edited from
SaaS -> Settings. The master password is never hardcoded: it must be
the same value as the server admin_passwd (ODOO_ADMIN_PASSWD).
"""
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    esy_saas_master_password = fields.Char(
        string='Master Password',
        config_parameter='esy_saas.master_password',
        help='Master password of the Odoo server (the same value as '
             'admin_passwd / ODOO_ADMIN_PASSWD). Provisioning refuses '
             'to run without it. Never share it.',
    )
    esy_saas_base_domain = fields.Char(
        string='Base Domain',
        config_parameter='esy_saas.base_domain',
        default='odoo-esy.com',
        help='Base domain for client addresses: '
             'https://<subdomain>.<base domain>.',
    )
    esy_saas_odoo_bin = fields.Char(
        string='Odoo Binary',
        config_parameter='esy_saas.odoo_bin',
        default='odoo',
        help='Odoo executable used to install modules in a new client '
             'database.',
    )
    esy_saas_odoo_conf = fields.Char(
        string='Odoo Config File',
        config_parameter='esy_saas.odoo_conf',
        default='/etc/odoo/odoo.conf',
        help='Odoo configuration file used when installing modules in '
             'a new client database.',
    )
    # NOTE: the backup directory and the billing grace days are owned by
    # their own modules (esy_saas_backup / esy_saas_billing) and live in
    # their settings — they are intentionally NOT defined here, because
    # two fields with the same name on res.config.settings would fail
    # installation with a duplicate-field error.
