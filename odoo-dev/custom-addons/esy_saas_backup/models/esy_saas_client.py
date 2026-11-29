"""``esy.saas.client`` extension: backup statistics + manual backup.

Provides the compute logic for ``backup_count`` and
``last_backup_date`` from the ``esy.saas.backup`` records, and the
"Backup now" action used by the button on the client form.

NOTE: the field names ``backup_count`` / ``last_backup_date`` /
``db_name`` / ``state`` are taken from the SaaS layer design spec for
the ``esy.saas.client`` model (built in parallel by the ``esy_saas``
module). If the ``esy_saas`` module defines these fields with different
names or its own compute methods, this file must be reconciled with it.
"""

from odoo import _, api, fields, models


class EsySaasClient(models.Model):
    _inherit = "esy.saas.client"

    backup_ids = fields.One2many(
        "esy.saas.backup", "client_id", string="Backups",
    )
    backup_count = fields.Integer(
        string="Backup Count", compute="_compute_backup_stats",
    )
    last_backup_date = fields.Datetime(
        string="Last Backup Date", compute="_compute_backup_stats",
    )

    @api.depends("backup_ids", "backup_ids.state", "backup_ids.backup_date")
    def _compute_backup_stats(self):
        """Count successful backups; date of the newest successful one.

        Failed attempts are not counted: the numbers answer "how many
        usable backups does this client have, and how fresh is the
        newest one".
        """
        for client in self:
            successful = client.backup_ids.filtered(
                lambda backup: backup.state == "success"
            )
            client.backup_count = len(successful)
            client.last_backup_date = max(
                successful.mapped("backup_date"), default=False
            )

    def action_backup_now(self):
        """Run a backup for this one client now (button on the form)."""
        self.ensure_one()
        backup = self.env["esy.saas.backup"].run_backup_for_client(self)
        if backup.state == "success":
            notification_type = "success"
            message = _("Backup created successfully: %s") % backup.file_name
        else:
            notification_type = "danger"
            message = _("Backup failed: %s") % (backup.log or "")
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Backup"),
                "message": message,
                "type": notification_type,
                "sticky": False,
            },
        }
