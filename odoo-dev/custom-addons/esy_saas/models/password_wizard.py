# -*- coding: utf-8 -*-
"""One-time password wizard (esy.saas.password.wizard).

Shows a generated client admin password ONCE. The password is never
stored on the client record — it exists only in this transient wizard
until the admin closes it.
"""
from odoo import fields, models


class EsySaasPasswordWizard(models.TransientModel):
    _name = 'esy.saas.password.wizard'
    _description = 'SaaS One-Time Admin Password'

    client_id = fields.Many2one(
        'esy.saas.client', string='Client', required=True,
    )
    password = fields.Char(string='Admin Password', readonly=True)
    message = fields.Text(string='Message', readonly=True)
