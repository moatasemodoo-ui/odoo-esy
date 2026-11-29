"""SaaS backup settings (SaaS Settings / res.config.settings).

NOTE: the field ``esy_saas_backup_dir`` is defined here, in the backup
module, as specified in Module 3 of the SaaS design spec. The Module 1
section of the same spec also lists an ``esy_saas_backup_dir`` field in
the ``esy_saas`` settings; if the ``esy_saas`` module defines a field
with this same name, one of the two definitions must be removed or
Odoo will refuse to install with a duplicate-field error. The backup
module is the owner of this setting.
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
