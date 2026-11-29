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
to the caller so it can be shown ONCE in a wizard; it is never stored
in the database.
"""
import logging
import os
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


def verify_master_password(env):
    """Verify the master password against the server admin password.

    Reads the value from Settings (``esy_saas.master_password``) and
    checks it with ``odoo.tools.config.verify_admin_password`` — the
    same function the ``/web/database`` master-password gate
    (``odoo.service.db.check_super``) uses. Raises UserError when the
    value is missing or wrong. Direct ``exp_*`` database calls bypass
    that gate, so without this check the setting would be security
    theatre: a wrong value would block nothing.
    """
    password = get_master_password(env)
    if not odoo_config.verify_admin_password(password):
        raise UserError(_(
            'The SaaS master password in Settings does not match the '
            'server admin password (ODOO_ADMIN_PASSWD). Fix it in '
            'SaaS -> Settings before provisioning, resetting a '
            'password or deleting a database.'
        ))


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
        # Never load demo data into a client database.
        '--without-demo=all',
    ]
    # Database connection comes from the running server configuration,
    # so the CLI connects to the same PostgreSQL as this process.
    # The password is deliberately NOT passed as --db_password: a CLI
    # argument is visible to any OS user in `ps` output. It is passed
    # through the PGPASSWORD environment variable instead (see
    # install_modules); libpq reads it and the CLI never shows it.
    if _config_value('db_host'):
        cmd.append('--db_host=%s' % _config_value('db_host'))
    if _config_value('db_port'):
        cmd.append('--db_port=%s' % _config_value('db_port'))
    if _config_value('db_user'):
        cmd.append('--db_user=%s' % _config_value('db_user'))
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
    # The DB password reaches the CLI through PGPASSWORD (libpq reads
    # it), never as a --db_password argument (visible in `ps`).
    cli_env = dict(os.environ)
    if _config_value('db_password'):
        cli_env['PGPASSWORD'] = _config_value('db_password')
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=3600, env=cli_env,
        )
    except subprocess.TimeoutExpired:
        raise UserError(_(
            'Installing modules in the client database timed out '
            'after one hour. Check the server load and try again.'
        ))
    output = (result.stdout or '') + (result.stderr or '')
    if result.returncode != 0:
        tail = "\n".join(output.strip().splitlines()[-30:])
        raise UserError(_(
            'Installing modules in the client database failed '
            '(Odoo exited with code %s):\n%s'
        ) % (result.returncode, tail))
    _logger.info("esy_saas: module install in %s finished:\n%s",
                 db_name, "\n".join(output.strip().splitlines()[-10:]))
    return output


def _client_env(db_name):
    """Open a registry environment on a client database.

    Returns (registry, cr, env). The caller MUST close the cursor
    with ``close_client_env(registry, cr)``. The registry itself
    stays cached by Registry.new() and must NOT be destroyed.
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
        env.ref('base.main_company').write({'name': company_name})
        env.ref('base.user_admin').write({'lang': CLIENT_LANG})
        cr.commit()
    finally:
        close_client_env(registry, cr)


def _client_user_domain(active=None):
    """Domain for the countable users of a client database.

    Excludes the two built-in users — id 1 (the technical system
    user, base.user_root) and id 2 (the human admin, base.user_admin)
    — and share users (portal/public). In Odoo 19 there is no
    separate "odoobot" user: user 1 IS the system user, so excluding
    id 1 covers it. The public user is inactive by default, but
    excluding share users keeps portal users out of the plan's
    max-users count and out of suspend/reactivate either way.
    """
    domain = [('id', 'not in', [1, 2]), ('share', '=', False)]
    if active is not None:
        domain.append(('active', '=', active))
    return domain


def set_client_users_active(db_name, active, user_ids=None):
    """Activate/deactivate non-admin users in the client DB.

    With ``user_ids`` given, only those users are touched (used by
    reactivation, which must re-activate only the users the
    suspension deactivated — not users the client admin deactivated
    earlier for other reasons). Without it, all countable users in
    the target state are touched. Returns the list of user ids that
    were changed.
    """
    registry, cr, env = _client_env(db_name)
    try:
        domain = _client_user_domain(active=not active)
        if user_ids is not None:
            domain.append(('id', 'in', list(user_ids)))
        users = env['res.users'].search(domain)
        if users:
            users.write({'active': active})
        cr.commit()
        return users.ids
    finally:
        close_client_env(registry, cr)


def count_client_active_users(db_name):
    """Count active countable users in the client DB (see _client_user_domain)."""
    registry, cr, env = _client_env(db_name)
    try:
        return env['res.users'].search_count(
            _client_user_domain(active=True))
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
    """Set a new password for the admin user in the client DB."""
    registry, cr, env = _client_env(db_name)
    try:
        env.ref('base.user_admin').write({'password': new_password})
        cr.commit()
    finally:
        close_client_env(registry, cr)


def drop_client_database(db_name):
    """Drop a client database (also removes its filestore)."""
    exp_drop(db_name)
