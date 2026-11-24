import re

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class WhatsAppTemplateRule(models.Model):
    _name = 'whatsapp.template.rule'
    _description = 'WhatsApp Template Rule'
    _order = 'model_id'

    name = fields.Char(compute='_compute_name', store=True)
    model_id = fields.Many2one('ir.model', string='Business Model', required=True, ondelete='cascade', domain=[('transient', '=', False)])
    model_name = fields.Char(related='model_id.model', store=True, readonly=True)
    template_id = fields.Many2one('whatsapp.template', string='Approved WhatsApp Template', required=True, domain=[('status', '=', 'APPROVED')])
    report_id = fields.Many2one('ir.actions.report', string='PDF Report')
    report_record_path = fields.Char(string='Report Record Path', help='Optional relation path when the report uses another model. Example on a sales order: invoice_ids.')
    mapping_line_ids = fields.One2many('whatsapp.template.rule.line', 'rule_id', string='Automatic Values')
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('model_rule_unique', 'unique(model_id)', 'Only one WhatsApp template rule is allowed per business model.'),
    ]

    @api.depends('model_id.name', 'template_id.name')
    def _compute_name(self):
        for rule in self:
            rule.name = '%s — %s' % (rule.model_id.name or '', rule.template_id.name or '')

    @api.constrains('template_id', 'report_id', 'model_id', 'report_record_path')
    def _check_pdf_report_header(self):
        for rule in self:
            if rule.report_id and rule.template_id.header_format != 'DOCUMENT':
                raise UserError(_('Choose a WhatsApp template with a PDF document header when a PDF report is configured.'))
            if rule.report_id and rule.report_id.model != rule.model_name and not rule.report_record_path:
                raise UserError(_('Set a report record path when the PDF report uses a different model.'))

    def _value_for_path(self, record, path):
        self.ensure_one()
        value = record
        field = False
        field_owner = False
        for part in (path or '').split('.'):
            if getattr(value, '_name', False) and len(value) > 1:
                field = value._fields.get(part)
                if not field:
                    raise UserError(_('The mapped field path is invalid: %s') % path)
                field_owner = value[:1]
                mapped_values = value.mapped(part)
                value = sum(mapped_values) if field.type == 'monetary' else mapped_values
                continue
            if not part or not getattr(value, '_name', False) or part not in value._fields:
                raise UserError(_('The mapped field path is invalid: %s') % path)
            field_owner = value
            field = value._fields[part]
            value = value[part]
            if value is False or value is None or (getattr(value, '_name', False) and not value):
                return ''
        if field and field.type == 'monetary':
            currency = field_owner[field.currency_field] if field.currency_field in field_owner._fields else False
            if currency:
                amount = format(value, ',.%sf' % currency.decimal_places)
                return ('%s%s' % (currency.symbol, amount)) if currency.position == 'before' else ('%s %s' % (amount, currency.symbol))
        if getattr(value, '_name', False) and len(value) > 1:
            return ', '.join(value.mapped('display_name'))
        if isinstance(value, (list, tuple)):
            return ', '.join(str(item) for item in value)
        if hasattr(value, 'display_name'):
            return value.display_name
        return str(value)

    def values_for_record(self, record):
        self.ensure_one()
        if record._name != self.model_name:
            raise UserError(_('This WhatsApp rule is configured for a different business model.'))
        variable_numbers = sorted({int(item) for item in re.findall(r'\{\{\s*(\d+)\s*\}\}', self.template_id.body_text or '')})
        if variable_numbers and variable_numbers != list(range(1, len(variable_numbers) + 1)):
            raise UserError(_('Template variables must be numbered consecutively from {{1}}.'))
        mapping = {line.variable_number: line.field_path for line in self.mapping_line_ids}
        missing = [number for number in variable_numbers if not mapping.get(number)]
        if missing:
            raise UserError(_('Map every template variable in the WhatsApp Template Rules setup.'))
        return '\n'.join(self._value_for_path(record, mapping[number]) for number in variable_numbers)


class WhatsAppTemplateRuleLine(models.Model):
    _name = 'whatsapp.template.rule.line'
    _description = 'WhatsApp Template Variable Mapping'
    _order = 'variable_number, id'

    rule_id = fields.Many2one('whatsapp.template.rule', required=True, ondelete='cascade')
    variable_number = fields.Integer(string='Template Variable', required=True, default=1)
    field_path = fields.Char(string='Odoo Field Path', required=True, help='For example: name, partner_id.name, amount_total, or amount_residual.')
    _sql_constraints = [
        ('variable_rule_unique', 'unique(rule_id, variable_number)', 'Each template variable can only be mapped once.'),
    ]
