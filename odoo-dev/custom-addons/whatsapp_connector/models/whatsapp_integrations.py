from odoo import models, _
from odoo.exceptions import UserError


def _record_phone(record):
    for field_name in ('phone', 'mobile'):
        if field_name in record._fields and record[field_name]:
            return record[field_name]
    return False


def _open_whatsapp_composer(env, phone, display_name, partner=None, source_record=None):
    if not phone:
        raise UserError(_('Add a phone number to the customer first.'))

    conversation = env['whatsapp.conversation']._get_or_create_for_phone(phone, display_name)
    if partner and not conversation.partner_id:
        conversation.partner_id = partner.id

    record = source_record or partner
    context = {}
    if record:
        context.update({'default_business_model': record._name, 'default_business_res_id': record.id})
        rule = env['whatsapp.template.rule'].sudo().search([
            ('model_name', '=', record._name), ('active', '=', True),
        ], limit=1)
        if rule and rule.template_id.status == 'APPROVED':
            context.update({
                'default_template_rule_id': rule.id,
                'default_template_id': rule.template_id.id,
                'default_template_parameters': rule.values_for_record(record),
                'default_report_id': rule.report_id.id,
                'default_report_record_path': rule.report_record_path,
            })

    return conversation.with_context(**context).action_open_window()


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def action_open_whatsapp(self):
        self.ensure_one()
        return _open_whatsapp_composer(
            self.env,
            _record_phone(self),
            self.name,
            partner=self,
            source_record=self,
        )


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_open_whatsapp(self):
        self.ensure_one()
        partner = self.partner_id
        return _open_whatsapp_composer(
            self.env,
            _record_phone(partner),
            partner.name,
            partner=partner,
            source_record=self,
        )


class AccountMove(models.Model):
    _inherit = 'account.move'

    def action_open_whatsapp(self):
        self.ensure_one()
        partner = self.partner_id
        return _open_whatsapp_composer(
            self.env,
            _record_phone(partner),
            partner.name,
            partner=partner,
            source_record=self,
        )


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def action_open_whatsapp(self):
        self.ensure_one()
        partner = self.partner_id
        return _open_whatsapp_composer(
            self.env,
            _record_phone(partner),
            partner.name,
            partner=partner,
            source_record=self,
        )


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    def action_open_whatsapp(self):
        self.ensure_one()
        partner = self.partner_id
        return _open_whatsapp_composer(
            self.env,
            _record_phone(self) or (_record_phone(partner) if partner else False),
            (partner.name if partner else False) or self.contact_name or self.name,
            partner=partner,
            source_record=self,
        )


class ProjectTask(models.Model):
    _inherit = 'project.task'

    def action_open_whatsapp(self):
        self.ensure_one()
        partner = self.partner_id
        return _open_whatsapp_composer(
            self.env,
            _record_phone(partner) if partner else False,
            partner.name if partner else self.name,
            partner=partner,
            source_record=self,
        )


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def action_open_whatsapp(self):
        self.ensure_one()
        partner = self.partner_id
        return _open_whatsapp_composer(
            self.env,
            _record_phone(partner) if partner else False,
            partner.name if partner else self.name,
            partner=partner,
            source_record=self,
        )
