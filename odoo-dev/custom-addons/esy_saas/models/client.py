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
import re

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError

from . import provisioning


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
        string='Backups', compute='_compute_backup_info',
        help='Number of backups (esy_saas_backup module).',
    )
    last_backup_date = fields.Datetime(
        string='Last Backup', compute='_compute_backup_info',
        help='Date of the latest backup (esy_saas_backup module).',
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

    @api.depends('db_name')
    def _compute_backup_info(self):
        """Backup counters (filled by the esy_saas_backup module).

        The backup model does not exist yet when only esy_saas is
        installed, so a missing model means 0 / no date instead of an
        error.
        """
        try:
            Backup = self.env['esy.saas.backup']
        except KeyError:
            for client in self:
                client.backup_count = 0
                client.last_backup_date = False
            return
        for client in self:
            backups = Backup.search([('client_id', '=', client.id)])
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
                continue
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
            vals['subdomain'] = self._normalise_subdomain(vals['subdomain'])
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
        if not self.env.user.has_group('esy_saas.group_saas_manager'):
            raise AccessError(_(
                'Only a SaaS Manager can do this. Ask a SaaS Manager.'
            ))

    # ------------------------------------------------------------------
    # Provisioning (idempotent)
    # ------------------------------------------------------------------
    def action_provision(self):
        """Provision the client database. Safe to run more than once.

        1. Checks the master password is set (fails clearly if not).
        2. Creates the database when it does not exist yet; when it
           already exists, creation is skipped and the log says so.
        3. Installs the modules allowed by the PLAN record (nothing is
           hardcoded here — an empty plan means no extra modules).
        4. Configures the new database (company name, admin language).
        5. Shows the generated admin password ONCE in a wizard.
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
        provisioning.get_master_password(self.env)
        password = provisioning.generate_admin_password()
        self.write({'provision_state': 'provisioning'})
        self._log(_('Provisioning started for database %s.') % self.db_name)
        try:
            if provisioning.database_exists(self.db_name):
                self._log(_(
                    'Database %s already exists: creation skipped.'
                ) % self.db_name)
            else:
                provisioning.create_client_database(
                    self.db_name, provisioning.CLIENT_LANG,
                    self.contact_email, password)
                self._log(_('Database %s created.') % self.db_name)
            module_names = (
                self.plan_id.allowed_module_ids.mapped('name')
                if self.plan_id else []
            )
            if module_names:
                provisioning.install_modules(
                    self.env, self.db_name, module_names)
                self._log(_('Modules installed: %s.') % ', '.join(module_names))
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
            self.write({'provision_state': 'failed'})
            self._log(_('Provisioning failed: %s') % exc)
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
        return self._open_password_wizard(
            password,
            _('Provisioning finished. Save this admin password now — '
              'it is shown only once and is never stored.'),
        )

    def _open_password_wizard(self, password, message):
        wizard = self.env['esy.saas.password.wizard'].create({
            'client_id': self.id,
            'password': password,
            'message': message,
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'esy.saas.password.wizard',
            'res_id': wizard.id,
            'view_mode': 'form',
            'target': 'new',
        }

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def action_suspend(self):
        """Suspend the client: state + deactivate non-admin users."""
        self._require_manager()
        for client in self:
            if client.provision_state == 'provisioned':
                changed = provisioning.set_client_users_active(
                    client.db_name, False)
                client._log(_(
                    'Suspended: %s non-admin user(s) deactivated in %s.'
                ) % (changed, client.db_name))
            client.write({'state': 'suspended'})
            client.subscription_ids.filtered(
                lambda s: s.state in ('trial', 'active')
            ).write({'state': 'suspended'})

    def action_reactivate(self):
        """Reactivate the client: state + reactivate non-admin users."""
        self._require_manager()
        for client in self:
            if client.provision_state == 'provisioned':
                changed = provisioning.set_client_users_active(
                    client.db_name, True)
                client._log(_(
                    'Reactivated: %s non-admin user(s) activated in %s.'
                ) % (changed, client.db_name))
            client.write({'state': 'active'})
            client.subscription_ids.filtered(
                lambda s: s.state == 'suspended'
            ).write({'state': 'active'})

    def action_cancel(self):
        """Cancel the client and its subscriptions.

        NEVER deletes the database: the data stays available until the
        admin explicitly deletes it (see action_delete_database).
        """
        self._require_manager()
        for client in self:
            client.write({'state': 'cancelled'})
            client.subscription_ids.filtered(
                lambda s: s.state != 'cancelled'
            ).write({'state': 'cancelled'})
            client._log(_('Cancelled. The database was NOT deleted.'))

    def action_reset_admin_password(self):
        """Generate a new admin password for the client database."""
        self._require_manager()
        self.ensure_one()
        if self.provision_state != 'provisioned':
            raise UserError(_(
                'The client database is not provisioned yet, so there '
                'is no admin password to reset.'
            ))
        password = provisioning.generate_admin_password()
        provisioning.reset_client_admin_password(self.db_name, password)
        self.write({'admin_password_generated': True})
        self._log(_('Admin password reset.'))
        return self._open_password_wizard(
            password,
            _('Admin password reset. Save this password now — it is '
              'shown only once and is never stored.'),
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
        provisioning.drop_client_database(self.db_name)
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
        active users (admin excluded) with the plan's max users, and the
        installed modules with the plan's allowed modules. Violations
        are written to the client record; the SaaS manager decides.
        All limits come from the plan record — nothing is hardcoded.
        """
        clients = self.search([
            ('provision_state', '=', 'provisioned'),
            ('state', 'in', ('trial', 'active')),
        ])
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
                        managed = set(self.env['esy.saas.plan'].search(
                            []).mapped('allowed_module_ids.name'))
                        extra = sorted((installed & managed) - allowed)
                        if extra:
                            violations.append(_(
                                'Modules installed that the plan does not '
                                'allow: %s.'
                            ) % ', '.join(extra))
                client.write({
                    'plan_violation': '\n'.join(violations) if violations
                    else False,
                })
            except Exception as exc:
                client.write({
                    'plan_violation': _(
                        'Plan check failed: %s' % exc),
                })
