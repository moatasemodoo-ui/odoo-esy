# -*- coding: utf-8 -*-
"""SaaS Client (esy.saas.client).

One record = one customer company with its own Odoo database
(``esy_<subdomain>``). Lifecycle: trial -> active -> suspended ->
active ... ; expired when the trial ends; cancelled closes the
subscription but NEVER deletes the database automatically.

Provisioning is idempotent: running it twice on the same client skips
the database creation when the database already exists and continues
with the module installation and configuration.
"""
import json
import logging
import re

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError

from . import provisioning

_logger = logging.getLogger(__name__)


class EsySaasClient(models.Model):
    _name = 'esy.saas.client'
    _description = 'SaaS Client'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='Client Name', required=True, tracking=True)
    subdomain = fields.Char(
        string='Subdomain', required=True, tracking=True,
        help='Lowercase letters, digits and dashes only, e.g. acme. '
             'The client database is esy_<subdomain> and the address is '
             'https://<subdomain>.<base domain>.',
    )
    contact_name = fields.Char(string='Contact Name')
    contact_email = fields.Char(
        string='Contact Email',
        help='Becomes the admin login of the client database.',
    )
    contact_phone = fields.Char(string='Contact Phone')
    plan_id = fields.Many2one(
        'esy.saas.plan', string='Plan', tracking=True,
        help='The plan defines the price, trial days, max users and '
             'allowed modules. Change the plan record to change what '
             'this client gets — no code change needed.',
    )
    state = fields.Selection([
        ('trial', 'Trial'),
        ('active', 'Active'),
        ('suspended', 'Suspended'),
        ('expired', 'Expired'),
        ('cancelled', 'Cancelled'),
    ], string='State', default='trial', required=True, tracking=True)
    suspended_from_state = fields.Selection([
        ('trial', 'Trial'),
        ('active', 'Active'),
        ('suspended', 'Suspended'),
        ('expired', 'Expired'),
        ('cancelled', 'Cancelled'),
    ], string='State Before Suspension', readonly=True, copy=False,
        help='State the client had before it was suspended, so '
             'reactivation restores it (a trial stays a trial) instead '
             'of always becoming active.')
    suspended_user_ids = fields.Text(
        string='Suspended User IDs', readonly=True, copy=False,
        help='JSON list of the client-database user ids that the '
             'suspension deactivated. Reactivation re-activates only '
             'these users — users the client admin deactivated earlier '
             'for other reasons stay inactive.',
    )
    db_name = fields.Char(
        string='Database Name', compute='_compute_db_name', store=True,
        readonly=True,
        help='esy_<subdomain>.',
    )
    db_url = fields.Char(
        string='Database URL', compute='_compute_db_url',
        help='https://<subdomain>.<base domain>.',
    )
    provision_state = fields.Selection([
        ('not_provisioned', 'Not Provisioned'),
        ('provisioning', 'Provisioning'),
        ('provisioned', 'Provisioned'),
        ('failed', 'Failed'),
    ], string='Provisioning State', default='not_provisioned',
        required=True, tracking=True)
    provision_log = fields.Text(string='Provisioning Log', readonly=True)
    admin_password_generated = fields.Boolean(
        string='Admin Password Generated', default=False, readonly=True,
        help='True after an admin password was generated. The password '
             'itself is shown once and is never stored.',
    )
    plan_violation = fields.Text(
        string='Plan Violations', readonly=True,
        help='Violations found by the daily plan-enforcement cron '
             '(too many users, or modules installed that the plan does '
             'not allow). Violations never suspend a client automatically; '
             'the SaaS manager decides what to do.',
    )
    backup_count = fields.Integer(
        string='Backup Count', compute='_compute_backup_info',
        help='Number of successful backups (esy_saas_backup module).',
    )
    last_backup_date = fields.Datetime(
        string='Last Backup Date', compute='_compute_backup_info',
        help='Date of the latest successful backup (esy_saas_backup module).',
    )
    subscription_ids = fields.One2many(
        'esy.saas.subscription', 'client_id', string='Subscriptions',
    )
    note = fields.Text(string='Notes')

    _unique_subdomain = models.Constraint(
        'UNIQUE(subdomain)',
        'This subdomain is already used by another client.',
    )
    _check_subdomain = models.Constraint(
        "CHECK(subdomain ~ '^[a-z0-9][a-z0-9-]*$')",
        'The subdomain may only contain lowercase letters, digits and '
        'dashes, and must start with a letter or a digit.',
    )

    # ------------------------------------------------------------------
    # Computed fields
    # ------------------------------------------------------------------
    @api.depends('subdomain')
    def _compute_db_name(self):
        for client in self:
            client.db_name = (
                'esy_%s' % client.subdomain if client.subdomain else False
            )

    @api.depends('subdomain')
    def _compute_db_url(self):
        base_domain = provisioning.get_base_domain(self.env)
        for client in self:
            client.db_url = (
                'https://%s.%s' % (client.subdomain, base_domain)
                if client.subdomain else False
            )

    def _compute_backup_info(self):
        """Backup counters (successful backups only).

        This is the SINGLE definition of these fields: the backup
        module must not redefine them (it only adds the ``backup_ids``
        list). Only successful backups are counted, so the numbers
        answer "how many usable backups does this client have, and
        how fresh is the newest one".

        No ``@api.depends``: the value depends on records of the
        backup model, which this module cannot declare as a
        dependency (the model may not exist). As a non-stored field
        it is recomputed on every request, so the displayed value is
        always current. When the backup module is not installed the
        model does not exist yet, so a missing model means 0 / no
        date instead of an error; ``sudo()`` is used so a user
        without backup-model access still sees the numbers.
        """
        try:
            Backup = self.env['esy.saas.backup'].sudo()
        except (KeyError, AccessError):
            for client in self:
                client.backup_count = 0
                client.last_backup_date = False
            return
        for client in self:
            backups = Backup.search([
                ('client_id', '=', client.id),
                ('state', '=', 'success'),
            ])
            client.backup_count = len(backups)
            client.last_backup_date = (
                max(backups.mapped('backup_date')) if backups else False
            )

    # ------------------------------------------------------------------
    # Subdomain normalisation / validation
    # ------------------------------------------------------------------
    @api.constrains('subdomain')
    def _check_subdomain_value(self):
        for client in self:
            if not client.subdomain:
                raise ValidationError(_('Enter a subdomain.'))
            if client.subdomain != client.subdomain.strip().lower():
                raise ValidationError(_(
                    'The subdomain must be lowercase without spaces.'
                ))
            if not re.match(r'^[a-z0-9][a-z0-9-]*$', client.subdomain):
                raise ValidationError(_(
                    'The subdomain may only contain lowercase letters, '
                    'digits and dashes, and must start with a letter or '
                    'a digit.'
                ))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('subdomain'):
                vals['subdomain'] = self._normalise_subdomain(
                    vals['subdomain'])
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('subdomain'):
            # Renaming the subdomain of a provisioned client would
            # orphan its real database: db_name is a stored computed
            # field (esy_<subdomain>) but the database itself is not
            # renamed, so later calls would target a database that
            # does not exist. Forbid it; the client must be cancelled
            # and re-provisioned under a new subdomain instead.
            new_subdomain = self._normalise_subdomain(vals['subdomain'])
            for client in self:
                if (client.provision_state == 'provisioned'
                        and new_subdomain != client.subdomain):
                    raise ValidationError(_(
                        'The subdomain of a provisioned client cannot '
                        'be changed: it would orphan the database %s. '
                        'Cancel the client and create a new one under '
                        'the new subdomain instead.'
                    ) % client.db_name)
            vals['subdomain'] = new_subdomain
        return super().write(vals)

    @staticmethod
    def _normalise_subdomain(value):
        value = value.strip().lower().replace(' ', '-').replace('_', '-')
        return re.sub(r'-+', '-', value)

    # ------------------------------------------------------------------
    # Logging helper
    # ------------------------------------------------------------------
    def _log(self, message):
        for client in self:
            line = '[%s] %s' % (
                fields.Datetime.now().strftime('%Y-%m-%d %H:%M:%S'), message)
            client.write({
                'provision_log': (
                    (client.provision_log + '\n' if client.provision_log
                     else '') + line
                ),
            })

    def _require_manager(self):
        # NOTE: has_group() has NO superuser bypass in Odoo 19 — it
        # checks real group membership only. Crons run as user_root
        # (id 1) and webhooks run with sudo(), and neither is a member
        # of the SaaS manager group, so without this check they would
        # always fail here. env.su is True exactly in those trusted
        # server-side contexts (and for the superuser), so passing
        # when env.su is set is the correct gate.
        if self.env.su:
            return
        if not self.env.user.has_group('esy_saas.group_saas_manager'):
            raise AccessError(_(
                'Only a SaaS Manager can do this. Ask a SaaS Manager.'
            ))

    # ------------------------------------------------------------------
    # Provisioning (idempotent)
    # ------------------------------------------------------------------
    def action_provision(self):
        """Provision the client database. Safe to run more than once.

        1. Verifies the master password against the server admin
           password (a wrong value blocks provisioning here, instead
           of failing later inside the database call).
        2. Creates the database when it does not exist yet; when it
           already exists, creation is skipped and the log says so.
           A password is generated and shown ONLY on fresh creation:
           on the exists-path the database keeps its current admin
           password, so showing a fresh one would hand the manager a
           password that is not the database's password.
        3. Installs the modules allowed by the PLAN record (nothing is
           hardcoded here — an empty plan means no extra modules).
        4. Configures the new database (company name, admin language).
        5. On fresh creation, shows the generated admin password ONCE
           in a wizard (passed in the action context, never stored in
           the database).
        """
        self._require_manager()
        self.ensure_one()
        if not self.subdomain:
            raise UserError(_('Enter a subdomain first.'))
        if not self.contact_email:
            raise UserError(_(
                'Enter the contact email first: it becomes the admin '
                'login of the client database.'
            ))
        provisioning.verify_master_password(self.env)
        password = provisioning.generate_admin_password()
        created = False
        self.write({'provision_state': 'provisioning'})
        self._log(_('Provisioning started for database %s.') % self.db_name)
        try:
            if provisioning.database_exists(self.db_name):
                self._log(_(
                    'Database %s already exists: creation skipped. The '
                    'admin password was NOT changed.'
                ) % self.db_name)
            else:
                provisioning.create_client_database(
                    self.db_name, provisioning.CLIENT_LANG,
                    self.contact_email, password)
                created = True
                self._log(_('Database %s created.') % self.db_name)
            module_names = (
                self.plan_id.allowed_module_ids.mapped('name')
                if self.plan_id else []
            )
            if module_names:
                output = provisioning.install_modules(
                    self.env, self.db_name, module_names)
                self._log(_('Modules installed: %s.') % ', '.join(module_names))
                self._log(_('Module install output (last lines):\n%s')
                          % "\n".join(output.strip().splitlines()[-10:]))
            else:
                self._log(_(
                    'No modules are allowed on the plan, so no extra '
                    'modules were installed. Add modules to the plan '
                    '(SaaS -> Plans) and provision again.'
                ))
            provisioning.configure_client_database(self.db_name, self.name)
            self._log(_('Client database configured (company name, '
                        'admin language).'))
        except Exception as exc:
            # Commit the failure state BEFORE raising: a UserError
            # rolls the whole request transaction back, so without
            # this commit the 'failed' state and the failure log
            # would be lost and the "Provision Again" button could
            # never appear.
            self.write({'provision_state': 'failed'})
            self._log(_('Provisioning failed: %s') % exc)
            self.env.cr.commit()
            raise UserError(_(
                'Provisioning failed: %s'
            ) % exc) from exc
        paid = self.subscription_ids.filtered(
            lambda s: s.state == 'active')
        self.write({
            'provision_state': 'provisioned',
            'state': 'active' if paid else 'trial',
            'admin_password_generated': True,
        })
        self._log(_('Provisioning finished. State: %s.') % self.state)
        if not created:
            # The database already existed, so its admin password was
            # not changed: never show the freshly generated password,
            # it is not the database's password.
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Provisioning finished'),
                    'message': _(
                        'Database %s already existed. Modules were '
                        'installed and the configuration applied, but '
                        'the admin password was not changed.'
                    ) % self.db_name,
                    'type': 'info',
                    'sticky': False,
                },
            }
        return self._open_password_wizard(
            password,
            _('Provisioning finished. Save this admin password now — '
              'it is shown only once and is never stored in the '
              'database.'),
        )

    def _open_password_wizard(self, password, message):
        """Open the one-time password popup WITHOUT creating a record.

        The password is passed only in the action context and shown
        once. It is never written to the database — not even in the
        transient wizard table (a TransientModel is still a real DB
        table, vacuumed only after ~1h, and readable by any SaaS
        User through the old access rules). The wizard form has no
        Save button, so closing it creates nothing.
        """
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'esy.saas.password.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_client_id': self.id,
                'default_password': password,
                'default_message': message,
            },
        }

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def _deactivate_client_users(self):
        """Deactivate this client's users in its database.

        Returns the list of user ids that were deactivated (empty
        when the client is not provisioned). Raises UserError on a
        client-DB failure, so the caller can decide how to report it.
        """
        self.ensure_one()
        if self.provision_state != 'provisioned':
            return []
        try:
            return provisioning.set_client_users_active(self.db_name, False)
        except Exception as exc:
            raise UserError(_(
                'Could not reach the client database %s: %s'
            ) % (self.db_name, exc)) from exc

    def action_suspend(self):
        """Suspend the client: state + deactivate non-admin users.

        Remembers the pre-suspend state (client + subscriptions) and
        the exact user ids deactivated, so reactivation restores both
        instead of guessing. A client-database failure is reported
        cleanly (single record) or logged and skipped (multi-record),
        so one bad client never aborts the whole loop.
        """
        self._require_manager()
        single = len(self) == 1
        for client in self:
            try:
                deactivated = client._deactivate_client_users()
            except UserError as exc:
                if single:
                    raise
                _logger.warning(
                    "esy_saas: suspend failed for client %s (%s): %s",
                    client.id, client.db_name, exc)
                client._log(_('Suspend failed: %s') % exc)
                continue
            if deactivated:
                client._log(_(
                    'Suspended: %s non-admin user(s) deactivated in %s.'
                ) % (len(deactivated), client.db_name))
            subs = client.subscription_ids.filtered(
                lambda s: s.state in ('trial', 'active'))
            for sub in subs:
                sub.suspended_from_state = sub.state
            subs.write({'state': 'suspended'})
            client.write({
                'state': 'suspended',
                'suspended_from_state': client.state,
                'suspended_user_ids': json.dumps(deactivated),
            })

    def action_reactivate(self):
        """Reactivate the client: restore its pre-suspend state.

        Restores the state the client and its subscriptions had
        before suspension (a trial comes back as a trial, not as a
        paid subscription) and re-activates ONLY the users the
        suspension deactivated — users the client admin deactivated
        earlier for other reasons stay inactive.
        """
        self._require_manager()
        single = len(self) == 1
        for client in self:
            restore_state = client.suspended_from_state or 'active'
            try:
                user_ids = json.loads(client.suspended_user_ids or '[]')
            except (TypeError, ValueError):
                user_ids = []
            try:
                if client.provision_state == 'provisioned' and user_ids:
                    changed = provisioning.set_client_users_active(
                        client.db_name, True, user_ids=user_ids)
                    client._log(_(
                        'Reactivated: %s non-admin user(s) activated in %s.'
                    ) % (len(changed), client.db_name))
            except Exception as exc:
                if single:
                    raise UserError(_(
                        'Could not reactivate the client database %s: %s'
                    ) % (client.db_name, exc)) from exc
                _logger.warning(
                    "esy_saas: reactivate failed for client %s (%s): %s",
                    client.id, client.db_name, exc)
                client._log(_('Reactivate failed: %s') % exc)
                continue
            subs = client.subscription_ids.filtered(
                lambda s: s.state == 'suspended')
            for sub in subs:
                sub.write({
                    'state': sub.suspended_from_state or 'active',
                    'suspended_from_state': False,
                })
            client.write({
                'state': restore_state,
                'suspended_from_state': False,
                'suspended_user_ids': False,
            })

    def action_cancel(self):
        """Cancel the client and its subscriptions.

        Deactivates the client-database users too: a cancelled client
        keeps no access (unlike before, when cancel was label-only
        and the database stayed fully usable). NEVER deletes the
        database: the data stays available until the admin explicitly
        deletes it (see action_delete_database). A client-database
        failure leaves the client un-cancelled and is reported
        cleanly, so a failed deactivation never looks like a cancel.
        """
        self._require_manager()
        single = len(self) == 1
        for client in self:
            try:
                client._deactivate_client_users()
            except UserError as exc:
                if single:
                    raise
                _logger.warning(
                    "esy_saas: cancel failed for client %s (%s): %s",
                    client.id, client.db_name, exc)
                client._log(_('Cancel failed: %s') % exc)
                continue
            client.write({'state': 'cancelled'})
            client.subscription_ids.filtered(
                lambda s: s.state != 'cancelled'
            ).write({'state': 'cancelled'})
            client._log(_('Cancelled. The database was NOT deleted.'))

    def action_reset_admin_password(self):
        """Generate a new admin password for the client database.

        The password is shown once via the action context and is never
        stored in the database, so there is no wizard record whose
        creation could roll back after the password was already
        changed (which used to strand the admin with an unknown
        password). If the reset itself fails, the old password still
        works and no password is shown.
        """
        self._require_manager()
        self.ensure_one()
        if self.provision_state != 'provisioned':
            raise UserError(_(
                'The client database is not provisioned yet, so there '
                'is no admin password to reset.'
            ))
        provisioning.verify_master_password(self.env)
        password = provisioning.generate_admin_password()
        try:
            provisioning.reset_client_admin_password(self.db_name, password)
        except Exception as exc:
            raise UserError(_(
                'Could not reset the admin password of %s: %s'
            ) % (self.db_name, exc)) from exc
        self.write({'admin_password_generated': True})
        self._log(_('Admin password reset.'))
        return self._open_password_wizard(
            password,
            _('Admin password reset. Save this password now — it is '
              'shown only once and is never stored in the database.'),
        )

    def action_delete_database(self):
        """Drop the client database. Only for a cancelled client.

        Called only from the delete-confirmation wizard. There is no
        automatic deletion anywhere in this module.
        """
        self._require_manager()
        self.ensure_one()
        if self.state != 'cancelled':
            raise UserError(_(
                'A database can only be deleted for a cancelled client. '
                'Cancel the client first.'
            ))
        if not provisioning.database_exists(self.db_name):
            raise UserError(_(
                'Database %s does not exist.' % self.db_name
            ))
        provisioning.verify_master_password(self.env)
        try:
            provisioning.drop_client_database(self.db_name)
        except Exception as exc:
            raise UserError(_(
                'Could not delete database %s: %s'
            ) % (self.db_name, exc)) from exc
        self.write({
            'provision_state': 'not_provisioned',
            'admin_password_generated': False,
        })
        self._log(_('Database %s deleted by the SaaS manager.') % self.db_name)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Database Deleted'),
                'message': _('Database %s was deleted.') % self.db_name,
                'type': 'warning',
            },
        }

    # ------------------------------------------------------------------
    # Crons
    # ------------------------------------------------------------------
    @api.model
    def _cron_enforce_plans(self):
        """Daily plan enforcement: report violations, never auto-suspend.

        For each provisioned active/trial client, compares the number of
        active users (admin excluded) with the plan's max users, the
        installed modules with the plan's allowed modules, and the
        database size with the plan's storage limit. Violations are
        written to the client record; the SaaS manager decides.
        All limits come from the plan record — nothing is hardcoded.
        Clients without a plan escape all enforcement (a plan is
        optional); that is by design, not an oversight.
        """
        clients = self.search([
            ('provision_state', '=', 'provisioned'),
            ('state', 'in', ('trial', 'active')),
        ])
        # Managed modules are the same for every client: compute once.
        managed = set(self.env['esy.saas.plan'].search(
            []).mapped('allowed_module_ids.name'))
        for client in clients:
            try:
                violations = []
                if client.plan_id:
                    if client.plan_id.max_users:
                        count = provisioning.count_client_active_users(
                            client.db_name)
                        if count > client.plan_id.max_users:
                            violations.append(_(
                                'Too many active users: %s active, '
                                'plan allows %s.'
                            ) % (count, client.plan_id.max_users))
                    allowed = set(
                        client.plan_id.allowed_module_ids.mapped('name'))
                    if allowed:
                        installed = set(
                            provisioning.list_client_installed_modules(
                                client.db_name))
                        # Only modules that the SaaS plans manage are
                        # compared: dependencies pulled in automatically
                        # by Odoo (e.g. a module's own dependencies) are
                        # not a violation.
                        extra = sorted((installed & managed) - allowed)
                        if extra:
                            violations.append(_(
                                'Modules installed that the plan does not '
                                'allow: %s.'
                            ) % ', '.join(extra))
                    if client.plan_id.storage_limit_gb:
                        size_bytes = self._get_client_db_size(client.db_name)
                        limit_bytes = int(
                            client.plan_id.storage_limit_gb * (1024 ** 3))
                        if size_bytes is not None and size_bytes > limit_bytes:
                            violations.append(_(
                                'Storage over the plan limit: %s GB used, '
                                'plan allows %s GB.'
                            ) % (
                                round(size_bytes / (1024 ** 3), 2),
                                client.plan_id.storage_limit_gb,
                            ))
                client.write({
                    'plan_violation': '\n'.join(violations) if violations
                    else False,
                })
            except Exception as exc:
                client.write({
                    'plan_violation': _(
                        'Plan check failed: %s' % exc),
                })

    @api.model
    def _get_client_db_size(self, db_name):
        """Size of a client database in bytes (Postgres pg_database_size).

        Returns None when the size cannot be read (e.g. the database
        does not exist); the caller treats that as "no violation".
        """
        try:
            self.env.cr.execute(
                "SELECT pg_database_size(%s)", (db_name,))
            row = self.env.cr.fetchone()
            return row[0] if row else None
        except Exception:
            _logger.warning(
                "esy_saas: could not read size of database %s", db_name)
            return None
