# -*- coding: utf-8 -*-
"""Provisioning helpers for esy_saas.

All helpers work against a CLIENT database from the master process,
using only the verified Odoo 19 APIs:

- ``odoo.service.db.exp_create_database`` / ``list_dbs`` / ``exp_drop``
- the registry pattern (``odoo.modules.registry.Registry.new(db_name)``)
  used by ``odoo/service/db.py::_initialize_db``
- the Odoo CLI (subprocess) for module installation, with the binary and
  config paths read from ir.config_parameter (editable in Settings)

No secret is hardcoded anywhere: the master password is read from
``ir.config_parameter`` (``esy_saas.master_password``) and the database
connection values are read from the running server configuration
(``odoo.tools.config``). The generated client admin password is returned
to the caller so it can be shown ONCE in a wizard; it is never stored.
"""
import logging
import secrets
import subprocess

import odoo
from odoo.service.db import exp_create_database, exp_drop, list_dbs
from odoo.tools import config as odoo_config
from odoo.exceptions import UserError
from odoo import _

_logger = logging.getLogger(__name__)

CLIENT_LANG = 'ar_001'


def generate_admin_password():
    """Generate a random admin password (shown once, never stored)."""
    return secrets.token_urlsafe(12)


def get_master_password(env):
    """Read the master password from ir.config_parameter.

    It must be the same value as the server ``admin_passwd``
    (ODOO_ADMIN_PASSWD). Provisioning refuses to run without it, with a
    clear error telling the admin where to set it.
    """
    password = env['ir.config_parameter'].sudo().get_param(
        'esy_saas.master_password')
    if not password:
        raise UserError(_(
            'The SaaS master password is not set. Open SaaS -> Settings '
            'and enter the master password (the same value as the server '
            'admin_passwd) before provisioning a client.'
        ))
    return password


def get_base_domain(env):
    """Base domain for client URLs (editable in SaaS -> Settings)."""
    return (
        env['ir.config_parameter'].sudo().get_param(
            'esy_saas.base_domain', 'odoo-esy.com') or 'odoo-esy.com'
    ).strip()


def database_exists(db_name):
    """True when a database with this name already exists."""
    return db_name in list_dbs()


def create_client_database(db_name, lang, login, user_password):
    """Create the client database (blocking). Raises if it already exists."""
    exp_create_database(
        db_name, demo=False, lang=lang,
        user_password=user_password, login=login,
    )


def _odoo_cli_command(env, db_name, module_names):
    """Build the Odoo CLI command that installs modules in a client DB."""
    odoo_bin = (
        env['ir.config_parameter'].sudo().get_param(
            'esy_saas.odoo_bin', 'odoo') or 'odoo'
    ).strip()
    odoo_conf = (
        env['ir.config_parameter'].sudo().get_param(
            'esy_saas.odoo_conf', '/etc/odoo/odoo.conf') or '/etc/odoo/odoo.conf'
    ).strip()
    cmd = [
        odoo_bin, '-c', odoo_conf, '-d', db_name,
        '-i', ','.join(module_names), '--stop-after-init',
    ]
    # Database connection comes from the running server configuration,
    # so the CLI connects to the same PostgreSQL as this process.
    if _config_value('db_host'):
        cmd.append('--db_host=%s' % _config_value('db_host'))
    if _config_value('db_port'):
        cmd.append('--db_port=%s' % _config_value('db_port'))
    if _config_value('db_user'):
        cmd.append('--db_user=%s' % _config_value('db_user'))
    if _config_value('db_password'):
        cmd.append('--db_password=%s' % _config_value('db_password'))
    return cmd


def _config_value(key):
    """Read one value from the running server configuration (or False)."""
    try:
        return odoo_config[key]
    except KeyError:
        return False


def install_modules(env, db_name, module_names):
    """Install modules in the client DB via the Odoo CLI (subprocess).

    Returns the combined CLI output (last lines). Raises UserError when
    the CLI exits with an error. ``module_names`` comes only from the
    plan record (``esy.saas.plan.allowed_module_ids``) — never from
    hardcoded values in this file.
    """
    cmd = _odoo_cli_command(env, db_name, module_names)
    _logger.info("esy_saas: installing modules in %s: %s", db_name,
                 ",".join(module_names))
    result = subprocess.run(
        cmd, capture_output=True, text=True, timeout=3600,
    )
    output = (result.stdout or '') + (result.stderr or '')
    if result.returncode != 0:
        tail = "\n".join(output.strip().splitlines()[-30:])
        raise UserError(_(
            'Installing modules in the client database failed '
            '(Odoo exited with code %s):\n%s'
        ) % (result.returncode, tail))
    return output


def _client_env(db_name):
    """Open a registry environment on a client database.

    Returns (registry, cr, env). The caller MUST close the cursor and
    the registry, e.g. with::

        registry, cr, env = _client_env(db_name)
        try:
            ...
        finally:
            cr.close()
            registry._close()  # see close_client_env()
    """
    registry = odoo.modules.registry.Registry.new(db_name)
    cr = registry.cursor()
    env = odoo.api.Environment(cr, odoo.SUPERUSER_ID, {})
    return registry, cr, env


def close_client_env(registry, cr):
    """Close a client environment opened with _client_env().

    Closing the cursor releases the connection. The registry itself
    stays cached by Registry.new() and must NOT be destroyed.
    """
    cr.close()


def configure_client_database(db_name, company_name):
    """Set the company name and the admin language in the client DB."""
    registry, cr, env = _client_env(db_name)
    try:
        env['res.company'].browse(1).write({'name': company_name})
        env['res.users'].browse(2).write({'lang': CLIENT_LANG})
        cr.commit()
    finally:
        close_client_env(registry, cr)


def set_client_users_active(db_name, active):
    """Activate/deactivate all non-admin users in the client DB.

    The admin user (id 2) is ALWAYS excluded, so the client admin can
    still log in after a suspension. Returns the number of users changed.
    """
    registry, cr, env = _client_env(db_name)
    try:
        users = env['res.users'].search([
            ('id', '!=', 2),
            ('active', '=', not active),
        ])
        if users:
            users.write({'active': active})
        cr.commit()
        return len(users)
    finally:
        close_client_env(registry, cr)


def count_client_active_users(db_name):
    """Count active non-admin users in the client DB (admin id 2 excluded)."""
    registry, cr, env = _client_env(db_name)
    try:
        return env['res.users'].search_count([
            ('id', '!=', 2),
            ('active', '=', True),
        ])
    finally:
        close_client_env(registry, cr)


def list_client_installed_modules(db_name):
    """Technical names of the installed modules in the client DB."""
    registry, cr, env = _client_env(db_name)
    try:
        return env['ir.module.module'].search([
            ('state', '=', 'installed'),
        ]).mapped('name')
    finally:
        close_client_env(registry, cr)


def reset_client_admin_password(db_name, new_password):
    """Set a new password for the admin user (id 2) in the client DB."""
    registry, cr, env = _client_env(db_name)
    try:
        env['res.users'].browse(2).write({'password': new_password})
        cr.commit()
    finally:
        close_client_env(registry, cr)


def drop_client_database(db_name):
    """Drop a client database (also removes its filestore)."""
    exp_drop(db_name)
