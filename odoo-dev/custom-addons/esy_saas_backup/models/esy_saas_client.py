"""``esy.saas.client`` extension: backup list + manual backup.

Adds the ``backup_ids`` list (the backup records of this client) and
the "Backup now" action used by the button on the client form. The
``backup_count`` / ``last_backup_date`` counters are defined ONCE in
the ``esy_saas`` module (successful backups only); this module must
not redefine them.
"""

from odoo import _, fields, models


class EsySaasClient(models.Model):
    _inherit = "esy.saas.client"

    backup_ids = fields.One2many(
        "esy.saas.backup", "client_id", string="Backups",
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
