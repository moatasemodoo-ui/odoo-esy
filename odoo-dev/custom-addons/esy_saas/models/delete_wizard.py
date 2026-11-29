# -*- coding: utf-8 -*-
"""Delete-database confirmation wizard (esy.saas.delete.wizard).

Deleting a client database is a separate, explicit step: the admin
opens this wizard from the client form, reads the warning, and confirms.
The database is dropped only when the client is already cancelled.
"""
from odoo import fields, models


class EsySaasDeleteWizard(models.TransientModel):
    _name = 'esy.saas.delete.wizard'
    _description = 'SaaS Delete Database Confirmation'

    client_id = fields.Many2one(
        'esy.saas.client', string='Client', required=True,
    )
    db_name = fields.Char(
        string='Database Name', related='client_id.db_name', readonly=True,
    )

    def action_confirm(self):
        """Drop the database and close the wizard."""
        self.ensure_one()
        self.client_id.action_delete_database()
        return {'type': 'ir.actions.act_window_close'}
