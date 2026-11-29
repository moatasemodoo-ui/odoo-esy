# -*- coding: utf-8 -*-
"""One-time password wizard (esy.saas.password.wizard).

Shows a generated client admin password ONCE. The password is never
stored on the client record — and never in this wizard's table either:
the popup is opened with the password in the action context only (see
``esy.saas.client._open_password_wizard``), so no record is created
when the admin reads it. This model exists only so the form view has
somewhere to render; its table should stay empty.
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
