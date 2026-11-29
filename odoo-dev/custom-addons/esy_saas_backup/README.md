# SaaS Backup — `esy_saas_backup` (Odoo 19)

Automated per-client database backups for Odoo.Esy SaaS (one database
per client). Depends on `esy_saas`.

## What it does

- **Daily cron** (`SaaS: Daily Client Backups`, `data/backup_cron.xml`):
  backs up every client in state `trial` or `active`. Suspended,
  expired and cancelled clients are skipped.
- **Backup file**: a zip dump (`dump.sql` + filestore + `manifest.json`)
  created with the Odoo 19 API
  `odoo.service.db.dump_db(db_name, stream, backup_format='zip', with_filestore=True)`,
  stored at `<backup_dir>/<db_name>/<db_name>_YYYYMMDD_HHMMSS.zip`.
- **One record per attempt** (`esy.saas.backup`): client, database,
  file name/path/size, state (`success` / `failed`), date and log.
- **Failure isolation**: if one client's backup fails, a `failed`
  record is created with the error log and the cron continues with the
  next client. A partial file from a failed dump is removed.
- **Retention**: after each successful backup, only the last N
  successful backups are kept per client (default 7, setting
  `esy_saas_backup.keep_count`). Older files and their records are
  deleted. The newest backup is never deleted. Failed attempts are
  kept as a diagnostic log and are not pruned.
- **"Backup Now" button** on the client form runs a backup for that
  one client immediately and shows a success/failure notification.
- **Client form** shows `backup_count` (successful backups only) and
  `last_backup_date` (newest successful backup), plus the list of
  backups.

## Settings (Settings → SaaS Backups)

- **Backup Directory** (`esy_saas_backup.backup_dir`, default
  `/var/lib/odoo/saas-backups`): must be an absolute path; a relative
  value falls back to the default with a warning in the log.
- **Backups to Keep** (`esy_saas_backup.keep_count`, default 7,
  minimum 1).

## Privacy

Backups never leave the server: local files only, no upload, no
external service, no download action. Deleting a backup record also
deletes its file from disk (only when the file is inside the
configured backup directory).

## Access

- SaaS Manager (`esy_saas.group_saas_manager`): full access to backups.
- SaaS User (`esy_saas.group_saas_user`): read-only.

## Assumptions / reconcile with `esy_saas` before installing

The `esy_saas` module was still being built in parallel when this
module was written, so these points must be checked against it:

1. **Client fields**: this module assumes `esy.saas.client` has
   `db_name`, `state` (`trial`/`active`/…), `backup_count` and
   `last_backup_date`. It redefines the last two with its own compute
   (`@api.depends('backup_ids')`) counting **successful** backups only.
2. **View xmlid**: the client-form extension inherits
   `esy_saas.view_esy_saas_client_form` and expects a `<header>` and
   a `<sheet>` in that form. Update the `inherit_id` if the real
   xmlid differs.
3. **Menu parent**: the Backups menu hangs under
   `esy_saas.menu_esy_saas_root`. Update the parent if the real root
   menu xmlid differs.
4. **Settings field collision**: the design spec lists an
   `esy_saas_backup_dir` field in both the `esy_saas` settings and
   this module's settings. This module owns it; if `esy_saas`
   defines the same field on `res.config.settings`, remove one of
   the two definitions or installation will fail with a
   duplicate-field error.
5. **Groups**: the access file uses
   `esy_saas.group_saas_manager` / `esy_saas.group_saas_user` from
   the design spec; verify those group xmlids exist in `esy_saas`.

## Limits

- `file_size` is an Integer (bytes) per the design spec; a backup
  larger than ~2 GB would overflow it.
- Live installation was **not** tested here (no live Odoo in this
  environment): Python compile and XML well-formedness pass, but
  install/upgrade on a real database still needs to be run and the
  daily cron observed once.
