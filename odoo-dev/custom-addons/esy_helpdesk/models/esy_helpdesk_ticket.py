# -*- coding: utf-8 -*-
"""ESY Helpdesk tickets (esy.helpdesk.ticket).

Own implementation for Odoo.Esy on Odoo 19 Community. It imitates the
*idea* of an Enterprise helpdesk — a support ticket that moves through
stages until it is resolved — without copying any Enterprise code.
Odoo 19 Community has no helpdesk model at all, so this model is new;
``esy.`` keeps it from colliding with any future ``helpdesk`` module.
"""
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError

# Response deadline (hours) by priority. Kept deliberately simple:
# this is a first-response target, not a full Enterprise SLA policy.
RESPONSE_HOURS = {'0': 72, '1': 24, '2': 8, '3': 4}
OPEN_STAGES = ('new', 'in_progress', 'waiting_customer')


class EsyHelpdeskTicket(models.Model):
    _name = 'esy.helpdesk.ticket'
    _description = 'Helpdesk Ticket'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, create_date desc'
    _check_company_auto = True

    name = fields.Char(string='Ticket Number', required=True, copy=False,
                       default='New', tracking=True)
    subject = fields.Char(string='Subject', required=True, tracking=True)
    description = fields.Html(string='Description')
    partner_id = fields.Many2one(
        'res.partner', string='Customer', tracking=True,
        domain=[('customer_rank', '>', 0)])
    user_id = fields.Many2one(
        'res.users', string='Assignee', tracking=True,
        default=lambda self: self.env.user)
    company_id = fields.Many2one(
        'res.company', string='Company', required=True, tracking=True,
        default=lambda self: self.env.company)
    channel = fields.Selection([
        ('whatsapp', 'WhatsApp'),
        ('email', 'Email'),
        ('phone', 'Phone'),
        ('website', 'Website'),
    ], string='Channel', required=True, default='whatsapp', tracking=True)
    priority = fields.Selection([
        ('0', 'Low'),
        ('1', 'Normal'),
        ('2', 'High'),
        ('3', 'Urgent'),
    ], string='Priority', required=True, default='1', tracking=True)
    stage = fields.Selection([
        ('new', 'New'),
        ('in_progress', 'In Progress'),
        ('waiting_customer', 'Waiting for Customer'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    ], string='Stage', required=True, default='new', copy=False,
        tracking=True, group_expand='_group_expand_stage')
    order_id = fields.Many2one(
        'sale.order', string='Sale Order', tracking=True,
        domain="[('partner_id', '=', partner_id)]")
    conversation_id = fields.Many2one(
        'flousflow.whatsapp.conversation', string='WhatsApp Conversation',
        tracking=True, domain="[('partner_id', '=', partner_id)]")
    response_deadline = fields.Datetime(
        string='Response Deadline', compute='_compute_response_deadline',
        store=True, readonly=True,
        help='First-response target, computed from the priority.')
    first_response_at = fields.Datetime(
        string='First Response At', readonly=True, copy=False)
    response_time_hours = fields.Float(
        string='First Response Time (hours)',
        compute='_compute_response_time', store=True)
    is_overdue = fields.Boolean(
        string='Overdue', compute='_compute_is_overdue', store=True)
    active = fields.Boolean(string='Active', default=True)

    # Odoo 19 ignores the old list form; use models.Constraint instead.
    _ticket_number_unique = models.Constraint(
        'UNIQUE(name, company_id)',
        'Ticket number must be unique per company.')

    @api.model
    def _group_expand_stage(self, stages, domain, order=None):
        """Show every stage as a kanban column, even when empty."""
        return [key for key, _ in self._fields['stage'].selection]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'esy.helpdesk.ticket') or 'New'
        return super().create(vals_list)

    @api.depends('create_date', 'priority')
    def _compute_response_deadline(self):
        for ticket in self:
            hours = RESPONSE_HOURS.get(ticket.priority, 24)
            base = ticket.create_date or fields.Datetime.now()
            ticket.response_deadline = base + timedelta(hours=hours)

    @api.depends('create_date', 'first_response_at')
    def _compute_response_time(self):
        for ticket in self:
            if ticket.first_response_at and ticket.create_date:
                delta = ticket.first_response_at - ticket.create_date
                ticket.response_time_hours = delta.total_seconds() / 3600.0
            else:
                ticket.response_time_hours = 0.0

    @api.depends('response_deadline', 'stage')
    def _compute_is_overdue(self):
        now = fields.Datetime.now()
        for ticket in self:
            ticket.is_overdue = bool(
                ticket.response_deadline and ticket.stage in OPEN_STAGES
                and ticket.response_deadline < now)

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        if self.partner_id:
            if self.order_id and self.order_id.partner_id != self.partner_id:
                self.order_id = False
            if self.conversation_id \
                    and self.conversation_id.partner_id != self.partner_id:
                self.conversation_id = False

    def _check_stage_move(self, allowed_from, target_label):
        for ticket in self:
            if ticket.stage not in allowed_from:
                raise UserError(_(
                    'Ticket %(ticket)s cannot move to %(target)s from '
                    'its current stage.') % {
                        'ticket': ticket.name, 'target': target_label})

    def action_start(self):
        self._check_stage_move(('new', 'waiting_customer'), _('In Progress'))
        self.write({'stage': 'in_progress'})

    def action_wait_customer(self):
        self._check_stage_move(('new', 'in_progress'),
                               _('Waiting for Customer'))
        self.write({'stage': 'waiting_customer'})

    def action_resolve(self):
        self._check_stage_move(('new', 'in_progress', 'waiting_customer'),
                               _('Resolved'))
        self.write({'stage': 'resolved'})

    def action_close(self):
        self._check_stage_move(('resolved',), _('Closed'))
        self.write({'stage': 'closed'})

    def action_reopen(self):
        self._check_stage_move(('resolved', 'closed'), _('In Progress'))
        self.write({'stage': 'in_progress'})

    def action_record_first_response(self):
        """Stamp the first response time and note it in the chatter."""
        self.ensure_one()
        if not self.first_response_at:
            self.first_response_at = fields.Datetime.now()
            self.message_post(
                body=_('First response recorded by %s.') % self.env.user.name)
        if self.stage == 'new':
            self.stage = 'in_progress'
