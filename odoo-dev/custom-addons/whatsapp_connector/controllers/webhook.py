import hashlib
import hmac
import json
import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class WhatsAppWebhook(http.Controller):
    @http.route('/whatsapp/webhook', type='http', auth='public', methods=['GET'], csrf=False, save_session=False)
    def verify(self, **kwargs):
        params = request.env['ir.config_parameter'].sudo()
        expected = params.get_param('whatsapp_connector.verify_token')
        mode = kwargs.get('hub.mode') or kwargs.get('hub_mode')
        token = kwargs.get('hub.verify_token') or kwargs.get('hub_verify_token')
        challenge = kwargs.get('hub.challenge') or kwargs.get('hub_challenge')
        if mode == 'subscribe' and expected and hmac.compare_digest(str(token or ''), str(expected)):
            return request.make_response(str(challenge or ''), headers=[('Content-Type', 'text/plain')])
        return request.make_response('Forbidden', status=403)

    @http.route('/whatsapp/webhook', type='http', auth='public', methods=['POST'], csrf=False, save_session=False)
    def receive(self, **kwargs):
        raw = request.httprequest.get_data(cache=True)
        params = request.env['ir.config_parameter'].sudo()
        secret = params.get_param('whatsapp_connector.app_secret')
        signature = request.httprequest.headers.get('X-Hub-Signature-256', '')
        if not secret:
            return request.make_response('Webhook signature validation is not configured', status=503)
        expected = 'sha256=' + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return request.make_response('Invalid signature', status=403)
        try:
            payload = json.loads(raw.decode('utf-8') or '{}')
            if payload.get('object') == 'whatsapp_business_account':
                request.env['whatsapp.conversation'].sudo()._process_webhook_payload(payload)
            return request.make_response('EVENT_RECEIVED', status=200)
        except Exception:
            _logger.exception('Failed processing WhatsApp webhook')
            return request.make_response('Webhook processing failed', status=500)
