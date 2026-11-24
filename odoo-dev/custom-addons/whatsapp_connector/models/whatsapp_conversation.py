from datetime import datetime, timedelta

from odoo import api, fields, models, _
from markupsafe import escape


class WhatsAppConversation(models.Model):
    _name = 'whatsapp.conversation'
    _description = 'WhatsApp Conversation'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'last_message_date desc, id desc'

    name = fields.Char(required=True, tracking=True)
    phone = fields.Char(required=True, index=True, tracking=True)
    partner_id = fields.Many2one('res.partner', string='Contact', index=True)
    state = fields.Selection([('open', 'Open'), ('closed', 'Closed')], default='open', tracking=True)
    last_message_date = fields.Datetime(index=True)
    last_message_preview = fields.Char(compute='_compute_last_message_preview')
    last_customer_message_date = fields.Datetime(index=True, help='Latest inbound customer message. Free-form replies are allowed for 24 hours after it.')
    customer_service_window_open = fields.Boolean(compute='_compute_customer_service_window_open')
    wa_message_ids = fields.One2many('whatsapp.message', 'conversation_id', string='WhatsApp Messages')
    message_count = fields.Integer(compute='_compute_message_count')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company, required=True)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('phone_company_unique', 'unique(phone, company_id)', 'A conversation already exists for this phone number.'),
    ]

    @api.depends('message_ids')
    def _compute_message_count(self):
        for conversation in self:
            conversation.message_count = len(conversation.wa_message_ids)

    @api.depends('wa_message_ids.body', 'wa_message_ids.message_date')
    def _compute_last_message_preview(self):
        for conversation in self:
            latest = conversation.wa_message_ids.sorted(
                key=lambda message: (message.message_date or datetime.min, message.id)
            )[-1:]
            conversation.last_message_preview = (latest.body or '').replace('\n', ' ')[:120] if latest else False

    @api.depends('last_customer_message_date')
    def _compute_customer_service_window_open(self):
        cutoff = fields.Datetime.now() - timedelta(hours=24)
        for conversation in self:
            conversation.customer_service_window_open = bool(
                conversation.last_customer_message_date
                and conversation.last_customer_message_date >= cutoff
            )

    @api.model
    def _get_or_create_for_phone(self, phone, profile_name=None):
        normalized = ''.join(ch for ch in (phone or '') if ch.isdigit() or ch == '+')
        if not normalized:
            return self.browse()
        conversation = self.search([('phone', '=', normalized), ('company_id', '=', self.env.company.id)], limit=1)
        if conversation:
            if profile_name and conversation.name == conversation.phone:
                conversation.name = profile_name
            return conversation
        partner_domain = [('phone', '=', normalized)]
        if 'mobile' in self.env['res.partner']._fields:
            partner_domain = ['|', ('phone', '=', normalized), ('mobile', '=', normalized)]
        partner = self.env['res.partner'].search(partner_domain, limit=1)
        return self.create({
            'name': profile_name or (partner.name if partner else normalized),
            'phone': normalized,
            'partner_id': partner.id,
        })

    def action_compose_message(self):
        self.ensure_one()
        has_open_window = bool(
            self.last_customer_message_date
            and self.last_customer_message_date >= fields.Datetime.now() - timedelta(hours=24)
        )
        compose_context = {
            'default_conversation_id': self.id,
            'default_send_mode': 'template' if self.env.context.get('default_template_id') else ('text' if has_open_window else 'template'),
        }
        for key in ('default_template_rule_id', 'default_template_id', 'default_template_parameters',
                    'default_report_id', 'default_report_record_path', 'default_business_model', 'default_business_res_id'):
            if self.env.context.get(key):
                compose_context[key] = self.env.context[key]
        return {
            'type': 'ir.actions.act_window',
            'name': _('Send WhatsApp Message'),
            'res_model': 'whatsapp.compose.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': compose_context,
        }

    def action_send_chat_message(self, body):
        """Send a plain text reply from the inline conversation composer."""
        self.ensure_one()
        body = (body or '').strip()
        if not body:
            return False
        message = self.env['whatsapp.message'].create({
            'conversation_id': self.id,
            'direction': 'outbound',
            'body': body,
            'status': 'queued',
        })
        message.action_send()
        return message.id

    def action_open_window(self):
        """Open the full customer conversation in an Odoo dialog."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.name,
            'res_model': 'whatsapp.conversation',
            'res_id': self.id,
            'view_mode': 'form',
            'views': [(self.env.ref('whatsapp_connector.view_whatsapp_conversation_popup').id, 'form')],
            'target': 'new',
            'context': dict(self.env.context, dialog_size='large'),
        }

    def action_toggle_state(self):
        for conversation in self:
            conversation.state = 'closed' if conversation.state == 'open' else 'open'

    def _notify_incoming_customer_message(self, body, auto_open=False):
        self.ensure_one()
        view_id = self.env.ref('whatsapp_connector.view_whatsapp_conversation_popup').id
        action = {
            'type': 'ir.actions.act_window',
            'name': self.name,
            'res_model': 'whatsapp.conversation',
            'res_id': self.id,
            'view_mode': 'form',
            'views': [(view_id, 'form')],
            'target': 'new',
            'context': {'dialog_size': 'large'},
        }
        users = self.env['res.users'].sudo().search([
            ('active', '=', True),
            ('share', '=', False),
            ('company_ids', 'in', self.company_id.id),
        ])
        bus = self.env['bus.bus'].sudo()
        for user in users:
            bus._sendone(user.partner_id, 'whatsapp_incoming_message', {
                'conversation_id': self.id,
                'display_name': self.name,
                'body': body or '',
                'auto_open': auto_open,
                'action': action,
            })

    @api.model
    def _process_webhook_payload(self, payload):
        Message = self.env['whatsapp.message'].sudo()
        configured_phone_id = self.env['ir.config_parameter'].sudo().get_param('whatsapp_connector.phone_number_id')
        for entry in payload.get('entry', []):
            for change in entry.get('changes', []):
                value = change.get('value') or {}
                webhook_phone_id = (value.get('metadata') or {}).get('phone_number_id')
                if configured_phone_id and webhook_phone_id and str(webhook_phone_id) != str(configured_phone_id):
                    continue
                profile_by_phone = {}
                for contact in value.get('contacts', []):
                    wa_id = contact.get('wa_id')
                    if wa_id:
                        profile_by_phone[wa_id] = (contact.get('profile') or {}).get('name')
                for item in value.get('messages', []):
                    message_id = item.get('id')
                    if not message_id or Message.search_count([('external_id', '=', message_id)]):
                        continue
                    phone = item.get('from')
                    conversation = self._get_or_create_for_phone(phone, profile_by_phone.get(phone))
                    if not conversation:
                        continue
                    body = (item.get('text') or {}).get('body')
                    if not body:
                        body = '[%s message]' % (item.get('type') or 'unsupported')
                    timestamp = item.get('timestamp')
                    values = {
                        'conversation_id': conversation.id,
                        'direction': 'inbound',
                        'body': body,
                        'status': 'received',
                        'external_id': message_id,
                    }
                    if timestamp and str(timestamp).isdigit():
                        from datetime import datetime, timezone
                        values['message_date'] = datetime.fromtimestamp(int(timestamp), timezone.utc).replace(tzinfo=None)
                    Message.create(values)
                    inbound_at = values.get('message_date', fields.Datetime.now())
                    conversation.write({'last_message_date': inbound_at, 'last_customer_message_date': inbound_at, 'state': 'open'})
                    conversation.message_post(body=escape(body), message_type='comment', subtype_xmlid='mail.mt_note')
                    conversation._notify_incoming_customer_message(body, auto_open=True)
                for status_item in value.get('statuses', []):
                    message = Message.search([('external_id', '=', status_item.get('id'))], limit=1)
                    if not message:
                        continue
                    status = status_item.get('status')
                    if status in ('sent', 'delivered', 'read'):
                        message.status = status
                    elif status == 'failed':
                        errors = status_item.get('errors') or []
                        message.write({'status': 'failed', 'failure_reason': (errors[0].get('message') if errors else _('Message delivery failed'))})
