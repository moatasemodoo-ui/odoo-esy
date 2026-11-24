import base64
import logging
import re
from datetime import timedelta
from markupsafe import escape
import requests

from odoo import fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class WhatsAppMessage(models.Model):
    _name = 'whatsapp.message'
    _description = 'WhatsApp Message'
    _order = 'message_date, id'

    conversation_id = fields.Many2one('whatsapp.conversation', required=True, ondelete='cascade', index=True)
    direction = fields.Selection([('inbound', 'Received'), ('outbound', 'Sent')], required=True, index=True)
    body = fields.Text()
    message_date = fields.Datetime(default=fields.Datetime.now, required=True, index=True)
    status = fields.Selection([
        ('received', 'Received'), ('queued', 'Queued'), ('sent', 'Sent'),
        ('delivered', 'Delivered'), ('read', 'Read'), ('failed', 'Failed'),
    ], default='received', required=True, index=True)
    external_id = fields.Char(index=True, copy=False)
    failure_reason = fields.Char()
    template_id = fields.Many2one('whatsapp.template', string='Template', ondelete='set null')
    template_parameters = fields.Text(help='One positional BODY parameter per line, in the same order as the approved Meta template.')
    document_pdf = fields.Binary(string='Business PDF', attachment=True, copy=False)
    document_filename = fields.Char(string='Business PDF Filename', copy=False)

    _sql_constraints = [
        ('external_id_unique', 'unique(external_id)', 'This WhatsApp message was already received.'),
    ]

    def action_send(self):
        self.ensure_one()
        if self.direction != 'outbound':
            raise UserError(_('Only outgoing messages can be sent.'))
        params = self.env['ir.config_parameter'].sudo()
        token = params.get_param('whatsapp_connector.access_token')
        phone_id = params.get_param('whatsapp_connector.phone_number_id')
        version = params.get_param('whatsapp_connector.api_version', 'v27.0')
        if not token or not phone_id:
            raise UserError(_('Configure the WhatsApp Phone Number ID and Access Token in Settings first.'))
        url = 'https://graph.facebook.com/%s/%s/messages' % (version.strip('/'), phone_id)
        payload = {'messaging_product': 'whatsapp', 'recipient_type': 'individual', 'to': self.conversation_id.phone}
        if self.template_id:
            if self.template_id.status != 'APPROVED':
                raise UserError(_('Only approved templates can be sent.'))
            payload.update({
                'type': 'template',
                'template': {'name': self.template_id.name, 'language': {'code': self.template_id.language}},
            })
            components = []
            if self.template_id.header_format == 'DOCUMENT':
                if self.document_pdf:
                    media_id = self.template_id._upload_pdf_media(
                        base64.b64decode(self.document_pdf), self.document_filename or 'document.pdf',
                        token, phone_id, version,
                    )
                    filename = self.document_filename or 'document.pdf'
                else:
                    media_id = self.template_id._get_meta_media_id(token, phone_id, version)
                    filename = self.template_id.header_pdf_filename or (self.template_id.name + '.pdf')
                components.append({
                    'type': 'header',
                    'parameters': [{
                        'type': 'document',
                        'document': {
                            'id': media_id,
                            'filename': filename,
                        },
                    }],
                })
            numbers = sorted({int(number) for number in re.findall(r'\{\{\s*(\d+)\s*\}\}', self.template_id.body_text or '')})
            parameters = (self.template_parameters or '').split('\n') if numbers else []
            if numbers and (numbers != list(range(1, len(numbers) + 1)) or len(parameters) != len(numbers)):
                raise UserError(_('Provide exactly one value for every numbered template variable.'))
            parameters = [value.strip() for value in parameters]
            if parameters:
                components.append({
                    'type': 'body',
                    'parameters': [{'type': 'text', 'text': value} for value in parameters],
                })
            if components:
                payload['template']['components'] = components
        else:
            last_inbound = self.conversation_id.last_customer_message_date
            if not last_inbound or last_inbound < fields.Datetime.now() - timedelta(hours=24):
                raise UserError(_('The 24-hour customer service window has expired. Send an approved template to contact this customer.'))
            payload.update({'type': 'text', 'text': {'preview_url': False, 'body': self.body}})
        try:
            response = requests.post(url, json=payload,
                headers={'Authorization': 'Bearer %s' % token, 'Content-Type': 'application/json'}, timeout=20)
            data = response.json()
            if not response.ok:
                detail = data.get('error', {}).get('message') or response.text[:500]
                self.write({'status': 'failed', 'failure_reason': detail})
                raise UserError(_('WhatsApp API error: %s') % detail)
        except requests.RequestException as error:
            self.write({'status': 'failed', 'failure_reason': str(error)[:500]})
            raise UserError(_('Could not connect to WhatsApp: %s') % error)
        message_id = ((data.get('messages') or [{}])[0]).get('id')
        self.write({'status': 'sent', 'external_id': message_id})
        self.conversation_id.write({'last_message_date': self.message_date})
        self.conversation_id.message_post(body=escape(self.body or self.template_id.name), message_type='comment', subtype_xmlid='mail.mt_note')
        return True
