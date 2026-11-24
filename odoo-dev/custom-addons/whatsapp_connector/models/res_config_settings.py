import requests

from odoo import fields, models, _
from odoo.exceptions import UserError


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    whatsapp_webhook_url = fields.Char(string='Webhook URL', compute='_compute_whatsapp_webhook_url')

    def _compute_whatsapp_webhook_url(self):
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url', '')
        for settings in self:
            settings.whatsapp_webhook_url = base_url.rstrip('/') + '/whatsapp/webhook'

    whatsapp_api_version = fields.Char(
        string='Graph API version', config_parameter='whatsapp_connector.api_version',
        default='v27.0', help='Meta Graph API version, for example v27.0.',
    )
    whatsapp_business_account_id = fields.Char(
        string='WhatsApp Business Account ID', config_parameter='whatsapp_connector.business_account_id',
    )
    whatsapp_app_id = fields.Char(
        string='Meta App ID', config_parameter='whatsapp_connector.app_id',
        help='Required when creating a WhatsApp template with a PDF document header.',
    )
    whatsapp_phone_number_id = fields.Char(
        string='Phone Number ID', config_parameter='whatsapp_connector.phone_number_id',
    )
    whatsapp_access_token = fields.Char(
        string='Access Token', config_parameter='whatsapp_connector.access_token',
        groups='base.group_system',
    )
    whatsapp_verify_token = fields.Char(
        string='Webhook Verify Token', config_parameter='whatsapp_connector.verify_token',
        groups='base.group_system',
    )
    whatsapp_app_secret = fields.Char(
        string='Meta App Secret', config_parameter='whatsapp_connector.app_secret',
        groups='base.group_system', help='Optional; when set, inbound webhook signatures are checked.',
    )

    def action_test_whatsapp_connection(self):
        self.ensure_one()
        token = self.whatsapp_access_token
        phone_id = self.whatsapp_phone_number_id
        version = (self.whatsapp_api_version or 'v27.0').strip('/')
        if not token or not phone_id:
            raise UserError(_('Enter the Phone Number ID and access token first.'))
        try:
            response = requests.get(
                'https://graph.facebook.com/%s/%s' % (version, phone_id),
                params={'fields': 'display_phone_number,verified_name'},
                headers={'Authorization': 'Bearer %s' % token}, timeout=20,
            )
            data = response.json()
        except requests.RequestException as error:
            raise UserError(_('Could not connect to Meta: %s') % error)
        if not response.ok:
            raise UserError(_('Meta connection failed: %s') % data.get('error', {}).get('message', response.text[:400]))
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {
                'title': _('WhatsApp connection is active'),
                'message': _('%(name)s (%(phone)s) connected successfully.') % {
                    'name': data.get('verified_name', phone_id),
                    'phone': data.get('display_phone_number', phone_id),
                },
                'type': 'success', 'sticky': False,
            },
        }

    def action_sync_whatsapp_templates(self):
        self.ensure_one()
        if not self.whatsapp_access_token or not self.whatsapp_business_account_id:
            raise UserError(_('Enter the WhatsApp Business Account ID and access token first.'))
        return self.env['whatsapp.template'].sync_from_meta()

