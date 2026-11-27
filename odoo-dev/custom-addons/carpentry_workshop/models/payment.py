"""دفعات المنجرة (carpentry.order.payment).

كل دفعة تُرحَّل إلى قيد محاسبي حقيقي مُرحَّل:
- النقدي والتحويل البنكي والبطاقة: في «يومية المنجرة»
  (account.journal من نوع بنك).
- المحفظة (أي محفظة إلكترونية): في «يومية المحفظة»
  (account.journal من نوع بنك، رمز WALLET).
كلتا اليوميتين تظهران في لوحة «البنوك والصناديق» في المحاسبة.
المدفوع/المتبقي في الطلب يُحسب من الدفعات المرحّلة فعلاً فقط،
لا من سجل داخلي.

نمط القيد (سند قبض من عميل، Odoo 19):
- نوع القيد account.move هو 'entry' (قيد يومية عام؛ النوع
  'out_receipt' محجوز لمسار account.payment ولا يُنشأ يدوياً).
- مدين: الحساب البنكي الافتراضي لليومية (حساب أصول نقدية).
  دليل الحسابات هنا فيه حساب نقدي واحد فقط (البنك 101401)،
  فكل طرق الدفع — نقدي وتحويل وبطاقة ومحفظة — تُدين هذا
  الحساب (النقد يُودَع في البنك، وأموال المحافظ الإلكترونية
  تُحوَّل إلى البنك؛ لا يوجد حساب محفظة منفصل في دليل
  الحسابات). الفصل بين المحفظة وغيرها يكون باليومية لا بالحساب.
- دائن: حساب ذمم العميل المدينة (property_account_receivable_id)
  فيقلّ ما على العميل بقيمة الدفعة (دفعة مقدمة قبل الفاتورة).
- مرجع القيد هو رقم طلب المنجرة، والشريك هو عميل الطلب.
"""
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

JOURNAL_NAME = 'يومية المنجرة'
JOURNAL_CODE = 'MNJ'
JOURNAL_PARAM = 'carpentry_workshop.journal_id'

WALLET_JOURNAL_NAME = 'يومية المحفظة'
WALLET_JOURNAL_CODE = 'WALLET'
WALLET_JOURNAL_PARAM = 'carpentry_workshop.wallet_journal_id'


class CarpentryOrderPayment(models.Model):
    _name = 'carpentry.order.payment'
    _description = 'دفعة'
    _order = 'date desc, id desc'

    order_id = fields.Many2one(
        'carpentry.order', 'الطلب', required=True, ondelete='cascade')
    company_id = fields.Many2one(
        'res.company', 'الشركة', related='order_id.company_id',
        store=True, readonly=True)
    currency_id = fields.Many2one(
        'res.currency', 'العملة', related='order_id.currency_id',
        readonly=True)
    date = fields.Date(
        'التاريخ', default=fields.Date.context_today, required=True)
    amount = fields.Monetary('المبلغ', required=True)
    payment_method = fields.Selection([
        ('cash', 'نقداً'),
        ('transfer', 'تحويل بنكي'),
        ('card', 'بطاقة'),
        ('wallet', 'محفظة'),
    ], 'طريقة الدفع', default='cash', required=True)
    reference = fields.Char('المرجع')
    note = fields.Char('ملاحظة')
    state = fields.Selection([
        ('draft', 'مسودة'),
        ('posted', 'مرحّلة'),
        ('cancel', 'ملغاة'),
    ], 'الحالة', default='draft', copy=False)
    journal_entry_id = fields.Many2one(
        'account.move', 'القيد المحاسبي', readonly=True, copy=False)

    @api.constrains('amount', 'order_id', 'state')
    def _check_amount(self):
        for payment in self:
            if payment.amount <= 0:
                raise ValidationError('مبلغ الدفعة يجب أن يكون أكبر من صفر.')
            order = payment.order_id
            counted = sum(order.payment_ids.filtered(
                lambda p: p.state in ('draft', 'posted')).mapped('amount'))
            if counted > order.amount_total + 0.005:
                raise ValidationError(
                    'مجموع الدفعات (%s) يتجاوز إجمالي الطلب (%s).'
                    % (counted, order.amount_total))

    # ----- يوميتا المنجرة والمحفظة -----
    @api.model
    def _ensure_journal(self, name, code, param):
        """إرجاع يومية بالاسم/الرمز، وإنشاؤها إن لم تكن موجودة.
        لا تُنشأ نسخة مكررة أبداً: البحث أولاً بالرمز ثم بالاسم.
        النوع 'bank' لأن سندات القبض من العملاء قبض بنكي،
        ولأن يومية البنك تظهر في لوحة «البنوك والصناديق» في المحاسبة.
        يُحفظ معرّفها في ir.config_parameter.
        الحساب الافتراضي لليومية هو الحساب النقدي الوحيد في دليل
        الحسابات (البنك)؛ لا يوجد حساب محفظة منفصل."""
        ICP = self.env['ir.config_parameter'].sudo()
        Journal = self.env['account.journal'].sudo()
        journal = Journal
        raw = ICP.get_param(param)
        if raw:
            journal = Journal.browse(int(raw)).exists()
        if not journal:
            journal = Journal.search(
                [('code', '=', code),
                 ('company_id', '=', self.env.company.id)], limit=1)
        if not journal:
            journal = Journal.search(
                [('name', '=', name),
                 ('company_id', '=', self.env.company.id)], limit=1)
        if not journal:
            bank_journal = Journal.search(
                [('type', '=', 'bank'),
                 ('company_id', '=', self.env.company.id)], limit=1)
            default_account = bank_journal.default_account_id
            if not default_account:
                default_account = self.env['account.account'].sudo().search(
                    [('account_type', '=', 'asset_cash')], limit=1)
            if not default_account:
                raise UserError(
                    'لا يوجد حساب بنكي/نقدي في دليل الحسابات '
                    'لإنشاء اليومية "%s".' % name)
            journal = Journal.create({
                'name': name,
                'code': code,
                'type': 'bank',
                'company_id': self.env.company.id,
                'default_account_id': default_account.id,
                'show_on_dashboard': True,
            })
        ICP.set_param(param, journal.id)
        return journal

    @api.model
    def _ensure_carpentry_journal(self):
        """إرجاع «يومية المنجرة» (للنقدي والتحويل والبطاقة)."""
        return self._ensure_journal(
            JOURNAL_NAME, JOURNAL_CODE, JOURNAL_PARAM)

    @api.model
    def _ensure_wallet_journal(self):
        """إرجاع «يومية المحفظة» (لدفعات المحافظ الإلكترونية)."""
        return self._ensure_journal(
            WALLET_JOURNAL_NAME, WALLET_JOURNAL_CODE, WALLET_JOURNAL_PARAM)

    # ----- الترحيل والعكس -----
    def action_post(self):
        """ترحيل الدفعة: إنشاء قيد محاسبي مُرحَّل؛ في «يومية المنجرة»
        للنقدي والتحويل والبطاقة، وفي «يومية المحفظة» للمحفظة."""
        for payment in self:
            if payment.state != 'draft':
                raise UserError('الدفعة مرحّلة أو ملغاة بالفعل.')
            if payment.amount <= 0:
                raise UserError('مبلغ الدفعة يجب أن يكون أكبر من صفر.')
            order = payment.order_id
            posted_paid = sum(order.payment_ids.filtered(
                lambda p: p.state == 'posted').mapped('amount'))
            remaining = order.amount_total - posted_paid
            if payment.amount > remaining + 0.005:
                raise UserError(
                    'مبلغ الدفعة (%s) يتجاوز المتبقي على الطلب (%s).'
                    % (payment.amount, remaining))
            if payment.payment_method == 'wallet':
                journal = self._ensure_wallet_journal()
            else:
                journal = self._ensure_carpentry_journal()
            receivable = order.partner_id.property_account_receivable_id
            if not receivable:
                raise UserError(
                    'لا يوجد حساب ذمم مدينة للعميل %s.'
                    % order.partner_id.display_name)
            debit_account = journal.default_account_id
            if not debit_account:
                raise UserError(
                    'اليومية %s بلا حساب بنكي افتراضي.'
                    % journal.display_name)
            Move = self.env['account.move'].sudo()
            move = Move.create({
                'move_type': 'entry',
                'journal_id': journal.id,
                'date': payment.date or fields.Date.context_today(self),
                'ref': order.name,
                'partner_id': order.partner_id.id,
                'company_id': order.company_id.id,
                'currency_id': order.currency_id.id,
                'line_ids': [
                    (0, 0, {
                        'name': 'دفعة %s%s' % (
                            order.name,
                            ' - %s' % payment.reference
                            if payment.reference else ''),
                        'account_id': debit_account.id,
                        'debit': payment.amount,
                        'credit': 0.0,
                        'partner_id': order.partner_id.id,
                    }),
                    (0, 0, {
                        'name': 'دفعة %s' % order.name,
                        'account_id': receivable.id,
                        'debit': 0.0,
                        'credit': payment.amount,
                        'partner_id': order.partner_id.id,
                    }),
                ],
            })
            move.action_post()
            payment.write({
                'state': 'posted',
                'journal_entry_id': move.id,
            })
        return self.action_view_journal_entry()

    def action_reverse(self):
        """عكس الدفعة: عكس القيد المحاسبي وإلغاؤه، وإرجاع الدفعة
        إلى حالة ملغاة (فتعود قابلة للحذف، ويعود مبلغها إلى المتبقي)."""
        for payment in self:
            if payment.state != 'posted' or not payment.journal_entry_id:
                raise UserError('لا توجد دفعة مرحّلة لعكسها.')
            move = payment.journal_entry_id
            # _reverse_moves(cancel=True) ينشئ القيد العكسي ويرحّله بنفسه
            # ويسوّي سطوره مع سطور القيد الأصلي؛ لا نستدعي action_post
            # بعده (القيد العكسي مرحّل أصلاً).
            move._reverse_moves([{
                'date': fields.Date.context_today(self),
                'ref': 'عكس %s' % (move.ref or move.name),
            }], cancel=True)
            payment.write({'state': 'cancel'})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'تم عكس الدفعة',
                'message': 'عُكس القيد المحاسبي وأصبحت الدفعة ملغاة.',
                'type': 'success',
            },
        }

    def action_view_journal_entry(self):
        self.ensure_one()
        if not self.journal_entry_id:
            raise UserError('لا يوجد قيد محاسبي لهذه الدفعة بعد.')
        return {
            'type': 'ir.actions.act_window',
            'name': 'القيد المحاسبي',
            'res_model': 'account.move',
            'res_id': self.journal_entry_id.id,
            'view_mode': 'form',
        }

    def unlink(self):
        for payment in self:
            if payment.state == 'posted':
                raise UserError(
                    'لا يمكن حذف دفعة مرحّلة (القيد %s). '
                    'اعكس القيد المحاسبي أولاً من زر "عكس القيد" '
                    'ثم احذف الدفعة.'
                    % (payment.journal_entry_id.name or ''))
        return super().unlink()
