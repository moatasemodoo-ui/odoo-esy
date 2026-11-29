{
    "name": "SaaS Backup",
    "version": "19.0.1.0.0",
    "category": "Administration",
    "summary": "Automated per-client database backups for Odoo.Esy SaaS",
    "description": """
SaaS Backup for Odoo.Esy (Odoo 19 Community).

Automated daily backups of every active/trial client database, stored
as files on this server only (a zip dump with filestore, created with
``odoo.service.db.dump_db``). Includes per-client retention (keep the
last N successful backups, never delete the newest), a "Backup now"
button on the client form, and backup settings in SaaS Settings.

Backups never leave the server: no upload, no external service.
A failed backup for one client never crashes the whole daily cron:
the failure is recorded and the cron continues with the next client.
    """,
    "author": "Odoo.Esy",
    "license": "LGPL-3",
    "depends": ["esy_saas"],
    "data": [
        "security/ir.model.access.csv",
        "views/esy_saas_backup_views.xml",
        "views/esy_saas_client_views.xml",
        "views/esy_saas_backup_menus.xml",
        "data/backup_cron.xml",
    ],
    "installable": True,
    "application": False,
}
