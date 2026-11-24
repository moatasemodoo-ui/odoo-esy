import base64
import re

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class WhatsAppComposeWizard(models.TransientModel):
    _name = 'whatsapp.compose.wizard'
    _description = 'Compose WhatsApp Message'

    conversation_id = fields.Many2one('whatsapp.conversation', required=True, readonly=True)
    send_mode = fields.Selection([('text', 'Free-form text'), ('template', 'Approved template')], default='text', required=True)
    template_id = fields.Many2one('whatsapp.template', domain=[('status', '=', 'APPROVED')])
    template_parameters = fields.Text(help='Enter one parameter value per line for variables in the template body.')
    body = fields.Text()
    template_rule_id = fields.Many2one('whatsapp.template.rule', readonly=True)
    business_model = fields.Char(readonly=True)
    business_res_id = fields.Integer(readonly=True)
    report_id = fields.Many2one('ir.actions.report', string='PDF Report')
    report_record_path = fields.Char(readonly=True)

    @api.onchange('send_mode')
    def _onchange_send_mode(self):
        if self.send_mode == 'template':
            self.body = False
        else:
            self.template_id = False
            self.template_parameters = False

    @api.onchange('template_id')
    def _onchange_template_id(self):
        if self.template_id:
            self.body = self.template_id.body_text
            self.template_parameters = False
            if self.template_rule_id and self.business_model and self.business_res_id:
                record = self.env[self.business_model].browse(self.business_res_id).exists()
                if record and self.template_rule_id.template_id == self.template_id:
                    self.template_parameters = self.template_rule_id.values_for_record(record)

    def _render_business_pdf(self):
        self.ensure_one()
        if not self.report_id:
            return False, False
        if not self.business_model or not self.business_res_id:
            raise UserError(_('A business record is required to print this PDF report.'))
        business_record = self.env[self.business_model].browse(self.business_res_id).exists()
        if not business_record:
            raise UserError(_('The business document could not be found.'))
        report_records = business_record
        if self.report_id.model and self.report_id.model != self.business_model:
            if not self.report_record_path:
                raise UserError(_('Set a report record path in the WhatsApp Template Rules setup.'))
            for part in self.report_record_path.split('.'):
                if not part or not getattr(report_records, '_name', False) or part not in report_records._fields:
                    raise UserError(_('The configured report record path is invalid.'))
                report_records = report_records[part]
            if not getattr(report_records, '_name', False) or not report_records or report_records._name != self.report_id.model:
                raise UserError(_('The configured report record path did not find a record for this PDF report.'))
        pdf_content, _content_type = self.env['ir.actions.report']._render_qweb_pdf(
            self.report_id.report_name, report_records.ids,
        )
        filename = '%s.pdf' % (self.report_id.name or self.template_id.name or 'document')
        return base64.b64encode(pdf_content), filename

    def action_send(self):
        self.ensure_one()
        if self.send_mode == 'template' and not self.template_id:
            raise UserError(_('Select an approved template.'))
        if self.send_mode == 'text' and not self.body:
            raise UserError(_('Enter a message to send.'))
        if self.report_id and (not self.template_id or self.template_id.header_format != 'DOCUMENT'):
            raise UserError(_('Choose a template with a PDF document header to attach the business report.'))
        if self.report_id and self.send_mode != 'template':
            raise UserError(_('Choose template mode to send the configured business report.'))
        document_pdf, document_filename = self._render_business_pdf()
        message_body = self.body or self.template_id.body_text or self.template_id.name
        if self.send_mode == 'template' and self.template_id:
            values = (self.template_parameters or '').split('\n')
            for number, value in enumerate(values, 1):
                message_body = re.sub(r'\{\{\s*%s\s*\}\}' % number, value, message_body)
        message = self.env['whatsapp.message'].create({
            'conversation_id': self.conversation_id.id,
            'direction': 'outbound',
            'body': message_body,
            'template_id': self.template_id.id if self.send_mode == 'template' else False,
            'template_parameters': self.template_parameters if self.send_mode == 'template' else False,
            'document_pdf': document_pdf,
            'document_filename': document_filename,
            'status': 'queued',
        })
        message.action_send()
        return {'type': 'ir.actions.act_window_close'}
