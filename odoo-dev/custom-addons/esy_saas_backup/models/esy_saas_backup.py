"""SaaS client database backups (local files only).

One ``esy.saas.backup`` record per backup attempt. A successful backup is
a zip dump (dump.sql + filestore + manifest.json) written with the
verified Odoo 19 API::

    odoo.service.db.dump_db(db_name, stream,
                            backup_format='zip', with_filestore=True)

Backups never leave the server: files are written under the configured
backup directory (default ``/var/lib/odoo/saas-backups``) and are never
uploaded anywhere. A failed backup for one client is recorded with its
error log and never crashes the daily cron.
"""

import logging
import os

from odoo import _, api, fields, models
from odoo.service.db import dump_db

_logger = logging.getLogger(__name__)

DEFAULT_BACKUP_DIR = "/var/lib/odoo/saas-backups"
DEFAULT_KEEP_COUNT = 7


class EsySaasBackup(models.Model):
    _name = "esy.saas.backup"
    _description = "SaaS Backup"
    _order = "backup_date desc, id desc"
    _rec_name = "file_name"

    client_id = fields.Many2one(
        "esy.saas.client", string="Client", required=True, ondelete="cascade",
    )
    db_name = fields.Char(string="Database Name", readonly=True)
    file_name = fields.Char(string="File Name", readonly=True)
    file_path = fields.Char(string="File Path", readonly=True)
    file_size = fields.Float(string="File Size (bytes)", readonly=True,
                             help="Size of the backup file in bytes. A Float "
                                  "is used because a database zip can exceed "
                                  "the 2.1 GB limit of a 32-bit Integer.")
    state = fields.Selection(
        [("success", "Success"), ("failed", "Failed")],
        string="State", default="success", required=True,
    )
    backup_date = fields.Datetime(
        string="Backup Date", default=fields.Datetime.now, required=True,
    )
    log = fields.Text(string="Log")

    # ------------------------------------------------------------------
    # Configuration helpers
    # ------------------------------------------------------------------
    @api.model
    def _get_backup_dir(self):
        """Backup root directory from settings (absolute path only)."""
        backup_dir = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("esy_saas_backup.backup_dir", DEFAULT_BACKUP_DIR)
            or DEFAULT_BACKUP_DIR
        )
        if not os.path.isabs(backup_dir):
            _logger.warning(
                "SaaS backup directory %r is not absolute; "
                "falling back to %r.", backup_dir, DEFAULT_BACKUP_DIR
            )
            return DEFAULT_BACKUP_DIR
        return backup_dir

    @api.model
    def _get_keep_count(self):
        """Number of successful backups to keep per client (minimum 1)."""
        raw = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("esy_saas_backup.keep_count", DEFAULT_KEEP_COUNT)
        )
        try:
            keep_count = int(raw)
        except (TypeError, ValueError):
            return DEFAULT_KEEP_COUNT
        return max(1, keep_count)

    # ------------------------------------------------------------------
    # Backup service
    # ------------------------------------------------------------------
    @api.model
    def run_backup_for_client(self, client):
        """Dump one client's database to a zip file.

        Always returns an ``esy.saas.backup`` record: ``success`` with
        the file details, or ``failed`` with the error in ``log``.
        Never raises for a single-client failure, so the daily cron can
        continue with the next client.
        """
        db_name = client.db_name
        if not db_name:
            return self.create({
                "client_id": client.id,
                "db_name": False,
                "state": "failed",
                "log": _("No database name set for this client."),
            })

        backup_dir = os.path.join(self._get_backup_dir(), db_name)
        # Microseconds in the timestamp: two backups in the same second
        # would otherwise collide on the file name.
        timestamp = fields.Datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        file_name = "%s_%s.zip" % (db_name, timestamp)
        file_path = os.path.join(backup_dir, file_name)
        try:
            os.makedirs(backup_dir, exist_ok=True)
            with open(file_path, "wb") as stream:
                dump_db(db_name, stream, backup_format="zip", with_filestore=True)
            file_size = os.path.getsize(file_path)
            backup = self.create({
                "client_id": client.id,
                "db_name": db_name,
                "file_name": file_name,
                "file_path": file_path,
                "file_size": file_size,
                "state": "success",
                "log": _("Backup file created."),
            })
            _logger.info("SaaS backup created for %s: %s", db_name, file_path)
            self._apply_retention(client)
            return backup
        except Exception as exc:  # noqa: BLE001 - record it, never crash the cron
            _logger.exception("SaaS backup failed for %s", db_name)
            # Remove a partial file so a failed dump is never mistaken
            # for a usable backup.
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except OSError:
                _logger.warning("Could not remove partial backup %s", file_path)
            return self.create({
                "client_id": client.id,
                "db_name": db_name,
                "file_name": file_name,
                "file_path": False,
                "file_size": 0,
                "state": "failed",
                "log": str(exc),
            })

    @api.model
    def cron_daily_backup(self):
        """Daily cron: back up every provisioned trial/active client.

        Suspended, expired and cancelled clients are skipped, and so
        are clients that were never provisioned (they have no database
        to back up — without the provision_state filter every
        unprovisioned client would record a failed backup each day).
        One client's failure is logged and recorded; the cron always
        continues with the next client.
        """
        clients = self.env["esy.saas.client"].search(
            [
                ("state", "in", ["trial", "active"]),
                ("provision_state", "=", "provisioned"),
            ]
        )
        for client in clients:
            try:
                self.run_backup_for_client(client)
            except Exception:  # noqa: BLE001 - last-resort guard, keep going
                _logger.exception(
                    "SaaS daily backup: unexpected error for client %s",
                    client.display_name,
                )
        return True

    # ------------------------------------------------------------------
    # Retention
    # ------------------------------------------------------------------
    @api.model
    def _apply_retention(self, client):
        """Keep the last N successful backups; delete older ones.

        The newest backup is always kept (it is first in the ordered
        list and inside the kept window). Only successful backups are
        pruned; failed attempts are kept as a diagnostic log. Files are
        removed from disk only when they sit under the configured
        backup directory.
        """
        keep_count = self._get_keep_count()
        successful = self.search(
            [("client_id", "=", client.id), ("state", "=", "success")],
            order="backup_date desc, id desc",
        )
        to_delete = successful[keep_count:]
        if not to_delete:
            return
        backup_root = self._get_backup_dir()
        for backup in to_delete:
            self._delete_backup_file(backup, backup_root)
        to_delete.unlink()
        _logger.info(
            "SaaS backup retention for %s: removed %d old backup(s), "
            "kept %d.", client.db_name, len(to_delete), keep_count,
        )

    @api.model
    def _delete_backup_file(self, backup, backup_root):
        """Best-effort removal of one backup file from disk."""
        file_path = backup.file_path
        if not file_path:
            return
        # Safety: never delete outside the backup directory.
        if os.path.commonpath([backup_root, file_path]) != backup_root:
            _logger.warning(
                "SaaS backup file %s is outside %s; not deleting.",
                file_path, backup_root,
            )
            return
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except OSError:
            _logger.warning("Could not delete old backup file %s", file_path)

    def unlink(self):
        """Deleting a backup record also deletes its file from disk."""
        backup_root = self._get_backup_dir()
        for backup in self:
            self._delete_backup_file(backup, backup_root)
        return super().unlink()
