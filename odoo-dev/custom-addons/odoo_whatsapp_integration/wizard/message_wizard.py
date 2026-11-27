from odoo import models, fields, api, _
import html as html_lib
import re
import urllib.parse as parse

try:
    import html2text
except ImportError:  # html2text is missing from old odoo:19.0 images
    html2text = None


def _html_to_text(body_html):
    """Convert template HTML to plain text (WhatsApp wizard).

    Uses html2text when installed; otherwise strips tags with the
    standard library so the module still loads on old images.
    """
    if html2text is not None:
        return html2text.html2text(body_html or '')
    text = re.sub(r'<[^>]+>', ' ', body_html or '')
    return html_lib.unescape(re.sub(r'\s+', ' ', text)).strip()

class MessageError(models.TransientModel):
    _name = 'display.error.message'
    _description = 'Display Error Message'

    def get_message(self):
        if self.env.context.get("message", False):
            return self.env.context.get('message')
        return False

    name = fields.Text(string="Message", readonly=True, default=get_message)

class SendMessage(models.TransientModel):
    _name = 'whatsapp.wizard'
    _description = 'Whatsapp Message Wizard'

    user_id = fields.Many2one('res.partner', string="Recipient Name", default=lambda self: self.env[self._context.get('active_model')].browse(self.env.context.get('active_ids')).partner_id)
    mobile_number = fields.Char(related='user_id.phone', required=True)
    message = fields.Text(string="Message")
    model = fields.Char('mail.template.model_id')
    template_id = fields.Many2one('mail.template', 'Use template', index=True)

    @api.onchange('template_id')
    def onchange_template_id_wrapper(self):
        self.ensure_one()
        if not self.template_id:
            return
        res_id = self._context.get('active_id') or 1
        template = self.template_id
        rendered_body = template._render_field('body_html', [res_id])
        body_html = rendered_body.get(res_id, '')
        self.message = _html_to_text(body_html)

    def send_custom_message(self):
        if self.message and self.mobile_number:
            message_string = parse.quote(self.message)
            message_string = message_string[:(len(message_string) - 3)]
            number = self.user_id.phone
            link = "https://web.whatsapp.com/send?phone=" + number
            send_msg = {
                'type': 'ir.actions.act_url',
                'url': link + "&text=" + message_string,
                'target': 'new',
                'res_id': self.id,
            }
            return send_msg
