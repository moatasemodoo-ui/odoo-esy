"""SaaS backup settings (SaaS Settings / res.config.settings).

The backup directory and keep-count are owned by this module; the
``esy_saas`` settings deliberately do not define them.
"""

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    esy_saas_backup_dir = fields.Char(
        string="SaaS Backup Directory",
        config_parameter="esy_saas_backup.backup_dir",
        default="/var/lib/odoo/saas-backups",
    )
    esy_saas_backup_keep_count = fields.Integer(
        string="Backups to Keep per Client",
        config_parameter="esy_saas_backup.keep_count",
        default=7,
    )
