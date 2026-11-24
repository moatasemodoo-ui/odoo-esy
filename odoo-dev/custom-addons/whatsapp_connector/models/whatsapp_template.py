import base64
import logging
import re

import requests

from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class WhatsAppTemplate(models.Model):
    _name = 'whatsapp.template'
    _description = 'WhatsApp Message Template'
    _order = 'name, language'

    name = fields.Char(required=True, index=True)
    meta_template_id = fields.Char(string='Meta Template ID', index=True)
    language = fields.Char(required=True, default='en_US')
    category = fields.Selection([
        ('UTILITY', 'Utility'), ('MARKETING', 'Marketing'), ('AUTHENTICATION', 'Authentication'),
    ], default='UTILITY')
    status = fields.Selection([
        ('DRAFT', 'Draft'), ('APPROVED', 'Approved'), ('PENDING', 'Pending'),
        ('IN_APPEAL', 'In Appeal'), ('REJECTED', 'Rejected'), ('PAUSED', 'Paused'),
        ('DISABLED', 'Disabled'), ('PENDING_DELETION', 'Pending Deletion'),
        ('DELETED', 'Deleted'), ('LIMIT_EXCEEDED', 'Limit Exceeded'), ('ARCHIVED', 'Archived'),
        ('UNKNOWN', 'Unknown'),
    ], default='DRAFT', required=True)
    body_text = fields.Text()
    body_examples = fields.Text(help='One sample value per line for each numbered variable, in order.')
    header_format = fields.Selection([('NONE', 'No header'), ('DOCUMENT', 'PDF document')], default='NONE', required=True)
    header_pdf = fields.Binary(string='PDF Attachment', attachment=True)
    header_pdf_filename = fields.Char(string='PDF Filename')
    meta_media_id = fields.Char(string='Meta Media ID', copy=False, readonly=True)
    active = fields.Boolean(default=True)
    _sql_constraints = [
        ('meta_template_unique', 'unique(name, language)', 'A template with this name and language already exists.'),
    ]

    @api.model
    def _meta_config(self):
        params = self.env['ir.config_parameter'].sudo()
        token = params.get_param('whatsapp_connector.access_token')
        waba_id = params.get_param('whatsapp_connector.business_account_id')
        version = params.get_param('whatsapp_connector.api_version', 'v27.0').strip('/')
        if not token or not waba_id:
            raise UserError(_('Configure the WhatsApp Business Account ID and access token in Settings.'))
        return token, waba_id, version

    def write(self, values):
        editable_fields = {'name', 'language', 'category', 'body_text', 'body_examples', 'header_format', 'header_pdf', 'header_pdf_filename'}
        if editable_fields.intersection(values) and not self.env.context.get('whatsapp_meta_sync'):
            values = dict(values, status='DRAFT')
        if {'header_pdf', 'header_pdf_filename'}.intersection(values):
            values['meta_media_id'] = False
        return super().write(values)

    def _pdf_bytes(self):
        self.ensure_one()
        if not self.header_pdf:
            raise UserError(_('Attach a PDF file to this document-header template.'))
        try:
            content = base64.b64decode(self.header_pdf)
        except (ValueError, TypeError):
            raise UserError(_('The attached PDF file could not be read.'))
        if not content.startswith(b'%PDF-'):
            raise UserError(_('Only valid PDF files can be attached to a template.'))
        if len(content) > 100 * 1024 * 1024:
            raise UserError(_('The PDF file cannot exceed 100 MB.'))
        return content

    def _upload_template_pdf_handle(self, token, app_id, version):
        self.ensure_one()
        content = self._pdf_bytes()
        filename = self.header_pdf_filename or (self.name + '.pdf')
        base_url = 'https://graph.facebook.com/%s' % version
        try:
            session_response = requests.post(
                '%s/%s/uploads' % (base_url, app_id),
                params={'file_length': len(content), 'file_type': 'application/pdf', 'file_name': filename},
                headers={'Authorization': 'Bearer %s' % token}, timeout=30,
            )
            session_data = session_response.json()
            if not session_response.ok:
                detail = session_data.get('error', {}).get('message') or session_response.text[:400]
                raise UserError(_('Meta PDF upload session failed: %s') % detail)
            upload_id = session_data.get('id')
            if not upload_id:
                raise UserError(_('Meta did not return a PDF upload session ID.'))
            upload_response = requests.post(
                '%s/%s' % (base_url, upload_id), data=content,
                headers={'Authorization': 'OAuth %s' % token, 'file_offset': '0', 'Content-Type': 'application/octet-stream'}, timeout=60,
            )
            upload_data = upload_response.json()
        except requests.RequestException as error:
            raise UserError(_('Could not upload the PDF to Meta: %s') % error)
        except ValueError:
            raise UserError(_('Meta returned an unreadable response while uploading the PDF.'))
        if not upload_response.ok:
            detail = upload_data.get('error', {}).get('message') or upload_response.text[:400]
            raise UserError(_('Meta PDF upload failed: %s') % detail)
        handle = upload_data.get('h') or upload_data.get('handle')
        if not handle:
            raise UserError(_('Meta did not return a document handle for the PDF.'))
        return handle

    def _get_meta_media_id(self, token, phone_id, version):
        self.ensure_one()
        if self.meta_media_id:
            return self.meta_media_id
        content = self._pdf_bytes()
        filename = self.header_pdf_filename or (self.name + '.pdf')
        media_id = self._upload_pdf_media(content, filename, token, phone_id, version)
        self.sudo().write({'meta_media_id': media_id})
        return media_id

    def _upload_pdf_media(self, content, filename, token, phone_id, version):
        self.ensure_one()
        if not content.startswith(b'%PDF-'):
            raise UserError(_('Only valid PDF files can be sent as a document header.'))
        if len(content) > 100 * 1024 * 1024:
            raise UserError(_('The PDF file cannot exceed 100 MB.'))
        try:
            response = requests.post(
                'https://graph.facebook.com/%s/%s/media' % (version.strip('/'), phone_id),
                data={'messaging_product': 'whatsapp'},
                files={'file': (filename, content, 'application/pdf')},
                headers={'Authorization': 'Bearer %s' % token}, timeout=60,
            )
            data = response.json()
        except requests.RequestException as error:
            raise UserError(_('Could not upload the PDF for sending: %s') % error)
        except ValueError:
            raise UserError(_('Meta returned an unreadable response while uploading the PDF for sending.'))
        if not response.ok or not data.get('id'):
            detail = data.get('error', {}).get('message') or response.text[:400]
            raise UserError(_('Meta could not prepare the PDF for sending: %s') % detail)
        return str(data['id'])

    def action_submit_to_meta(self):
        self.ensure_one()
        if not self.name or not re.fullmatch(r'[a-z0-9_]{1,512}', self.name):
            raise UserError(_('Template name must use lowercase letters, numbers, and underscores only.'))
        if not self.body_text:
            raise UserError(_('Enter the template body before submitting it to Meta.'))

        variables = sorted({int(number) for number in re.findall(r'\{\{\s*(\d+)\s*\}\}', self.body_text)})
        examples = [line.strip() for line in (self.body_examples or '').splitlines() if line.strip()]
        if variables and variables != list(range(1, len(variables) + 1)):
            raise UserError(_('Template variables must be numbered consecutively from {{1}}.'))
        if variables and len(examples) != len(variables):
            raise UserError(_('Add one sample value for every numbered variable before submitting.'))

        token, waba_id, version = self._meta_config()
        component = {'type': 'BODY', 'text': self.body_text}
        if variables:
            component['example'] = {'body_text': [examples]}
        components = [component]
        if self.header_format == 'DOCUMENT':
            params = self.env['ir.config_parameter'].sudo()
            app_id = params.get_param('whatsapp_connector.app_id')
            if not app_id:
                raise UserError(_('Enter the Meta App ID in WhatsApp Settings before submitting a PDF template.'))
            handle = self._upload_template_pdf_handle(token, app_id, version)
            components.insert(0, {'type': 'HEADER', 'format': 'DOCUMENT', 'example': {'header_handle': [handle]}})
        payload = {
            'category': self.category or 'UTILITY',
            'components': components,
        }
        if not self.meta_template_id:
            payload.update({
                'name': self.name,
                'language': self.language or 'en_US',
                'allow_category_change': True,
            })
            url = 'https://graph.facebook.com/%s/%s/message_templates' % (version, waba_id)
        else:
            url = 'https://graph.facebook.com/%s/%s' % (version, self.meta_template_id)

        try:
            response = requests.post(url, json=payload,
                headers={'Authorization': 'Bearer %s' % token}, timeout=30)
            data = response.json()
        except requests.RequestException as error:
            raise UserError(_('Could not connect to Meta: %s') % error)
        except ValueError:
            raise UserError(_('Meta returned an unreadable response while submitting the template.'))
        if not response.ok:
            detail = data.get('error', {}).get('message') or response.text[:400]
            raise UserError(_('Meta rejected the template request: %s') % detail)

        status = data.get('status') or 'PENDING'
        if status not in dict(self._fields['status'].selection):
            status = 'UNKNOWN'
        values = {'status': status, 'category': data.get('category') or self.category}
        if data.get('id'):
            values['meta_template_id'] = str(data['id'])
        self.with_context(whatsapp_meta_sync=True).write(values)
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {
                'title': _('Template submitted to Meta'),
                'message': _('Meta received the template. Its status is %s; refresh templates after review.') % status,
                'type': 'success', 'sticky': False,
            },
        }

    @api.model
    def sync_from_meta(self):
        token, waba_id, version = self._meta_config()
        url = 'https://graph.facebook.com/%s/%s/message_templates' % (version, waba_id)
        templates = []
        params = {'fields': 'name,language,status,category,components', 'limit': 100}
        try:
            while url:
                response = requests.get(url, params=params, headers={'Authorization': 'Bearer %s' % token}, timeout=30)
                data = response.json()
                if not response.ok:
                    raise UserError(_('Meta template sync failed: %s') % data.get('error', {}).get('message', response.text[:400]))
                templates.extend(data.get('data', []))
                url = (data.get('paging') or {}).get('next')
                params = None
        except requests.RequestException as error:
            raise UserError(_('Could not connect to Meta: %s') % error)

        for item in templates:
            body_component = next((part for part in item.get('components', []) if part.get('type') == 'BODY'), {})
            header_component = next((part for part in item.get('components', []) if part.get('type') == 'HEADER'), {})
            body = body_component.get('text') or ''
            body_example = (body_component.get('example') or {}).get('body_text') or []
            body_examples = body_example[0] if body_example and isinstance(body_example[0], list) else body_example
            values = {
                'name': item.get('name'),
                'language': item.get('language') or 'en_US',
                'meta_template_id': str(item.get('id') or '') or False,
                'status': item.get('status') if item.get('status') in dict(self._fields['status'].selection) else 'UNKNOWN',
                'category': item.get('category') if item.get('category') in {'UTILITY', 'MARKETING', 'AUTHENTICATION'} else 'UTILITY',
                'body_text': body or '',
                'body_examples': '\n'.join(body_examples),
                'header_format': 'DOCUMENT' if header_component.get('format') == 'DOCUMENT' else 'NONE',
            }
            existing = self.search([('name', '=', values['name']), ('language', '=', values['language'])], limit=1)
            if existing:
                existing.with_context(whatsapp_meta_sync=True).write(values)
            else:
                self.create(values)
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'title': _('Templates synchronized'), 'message': _('%s templates loaded from Meta.') % len(templates), 'type': 'success'},
        }
