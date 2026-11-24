from odoo import api, fields, models, _
from odoo.exceptions import UserError


class WhatsAppNewConversation(models.TransientModel):
    _name = 'whatsapp.new.conversation'
    _description = 'Start a WhatsApp Conversation'

    partner_id = fields.Many2one('res.partner', string='Contact')
    name = fields.Char(string='Conversation Name')
    phone = fields.Char(string='WhatsApp Number', help='Enter the full international number, including the country code.')

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        if self.partner_id:
            self.name = self.partner_id.name
            for field_name in ('phone', 'mobile'):
                if field_name in self.partner_id._fields and self.partner_id[field_name]:
                    self.phone = self.partner_id[field_name]
                    break

    def action_open_conversation(self):
        self.ensure_one()
        phone = self.phone
        if self.partner_id:
            for field_name in ('phone', 'mobile'):
                if field_name in self.partner_id._fields and self.partner_id[field_name]:
                    phone = self.partner_id[field_name]
                    break
        if not phone:
            raise UserError(_('Select a contact with a phone number or enter the WhatsApp number.'))
        conversation = self.env['whatsapp.conversation']._get_or_create_for_phone(
            phone, self.name or (self.partner_id.name if self.partner_id else False),
        )
        if not conversation:
            raise UserError(_('Enter a valid WhatsApp phone number with its country code.'))
        if self.partner_id and not conversation.partner_id:
            conversation.partner_id = self.partner_id.id
        return conversation.action_open_window()
