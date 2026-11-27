"""تحويلات المحفظة (carpentry.wallet.transfer).

نقل أموال من «يومية المحفظة» إلى «يومية المنجرة» (البنك):
- دفعة العميل بالمحفظة تُرحَّل إلى حساب «محفظة إلكترونية»
  (حساب أصول نقدية مستقل، 101405) في «يومية المحفظة»،
  فأموال المحافظ لا تختلط بأموال البنك.
- التحويل ينقل المبلغ من المحفظة إلى البنك بقيد مُرحَّل:
  مدين حساب البنك، دائن حساب المحفظة، في يومية الوجهة (المنجرة).
- رصيد المحفظة = مجموع سطور حساب المحفظة في القيود المرحّلة
  (مدين - دائن)؛ لا يمكن تحويل أكثر منه.
- حذف التحويل المرحّل ممنوع؛ عكسه يعكس قيده ويعيده ملغياً.
"""
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class CarpentryWalletTransfer(models.Model):
    _name = 'carpentry.wallet.transfer'
    _description = 'تحويل محفظة'
    _order = 'date desc, id desc'

    date = fields.Date(
        'التاريخ', default=fields.Date.context_today, required=True)
    amount = fields.Monetary('المبلغ', required=True)
    order_id = fields.Many2one(
        'carpentry.order', 'الطلب', ondelete='set null',
        help='طلب المنجرة المرتبط بهذا التحويل (اختياري): يظهر '
             'التحويل في تبويب «الدفعات والتحويلات» داخل الطلب. '
             'التحويل من القائمة العامة قد يغطي أموال محفظة '
             'من عدة طلبات، فيبقى بلا طلب.')
    source_journal_id = fields.Many2one(
        'account.journal', 'من يومية', required=True, readonly=True,
        default=lambda s: s._default_wallet_journal(),
        help='يومية المحفظة (مصدر التحويل).')
    dest_journal_id = fields.Many2one(
        'account.journal', 'إلى يومية', required=True,
        domain=[('type', 'in', ('bank', 'cash'))],
        default=lambda s: s._default_carpentry_journal(),
        help='اليومية التي يُحوَّل إليها المبلغ (يومية المنجرة/البنك).')
    reference = fields.Char('المرجع')
    note = fields.Char('ملاحظة')
    state = fields.Selection([
        ('draft', 'مسودة'),
        ('posted', 'مرحّلة'),
        ('cancel', 'ملغاة'),
    ], 'الحالة', default='draft', copy=False)
    journal_entry_id = fields.Many2one(
        'account.move', 'القيد المحاسبي', readonly=True, copy=False)
    company_id = fields.Many2one(
        'res.company', 'الشركة', default=lambda s: s.env.company)
    currency_id = fields.Many2one(
        'res.currency', 'العملة',
        default=lambda s: s.env.company.currency_id)
    wallet_balance = fields.Monetary(
        'رصيد المحفظة', compute='_compute_wallet_balance',
        help='رصيد حساب المحفظة الإلكترونية من القيود المرحّلة '
             '(ما يمكن تحويله إلى البنك).')

    @api.model
    def _default_wallet_journal(self):
        return self.env['carpentry.order.payment'] \
            ._ensure_wallet_journal().id

    @api.model
    def _default_carpentry_journal(self):
        return self.env['carpentry.order.payment'] \
            ._ensure_carpentry_journal().id

    @api.depends('state', 'amount', 'date')
    def _compute_wallet_balance(self):
        balance = self.env['carpentry.order.payment'] \
            ._get_wallet_balance()
        for transfer in self:
            transfer.wallet_balance = balance

    @api.constrains('amount')
    def _check_amount(self):
        for transfer in self:
            if transfer.amount <= 0:
                raise ValidationError('مبلغ التحويل يجب أن يكون أكبر من صفر.')

    def action_post(self):
        """ترحيل التحويل: قيد مُرحَّل في يومية الوجهة (المنجرة):
        مدين حساب البنك، دائن حساب المحفظة."""
        Payment = self.env['carpentry.order.payment']
        for transfer in self:
            if transfer.state != 'draft':
                raise UserError('التحويل مرحّل أو ملغى بالفعل.')
            if transfer.amount <= 0:
                raise UserError('مبلغ التحويل يجب أن يكون أكبر من صفر.')
            wallet_account = Payment._ensure_wallet_account()
            balance = Payment._get_wallet_balance()
            if transfer.amount > balance + 0.005:
                raise UserError(
                    'مبلغ التحويل (%s) يتجاوز رصيد المحفظة (%s).'
                    % (transfer.amount, balance))
            dest_journal = transfer.dest_journal_id
            dest_account = dest_journal.default_account_id
            if not dest_account:
                raise UserError(
                    'اليومية %s بلا حساب بنكي افتراضي.'
                    % dest_journal.display_name)
            move = self.env['account.move'].sudo().create({
                'move_type': 'entry',
                'journal_id': dest_journal.id,
                'date': transfer.date or fields.Date.context_today(self),
                'ref': transfer.reference or 'تحويل محفظة',
                'company_id': transfer.company_id.id,
                'currency_id': transfer.currency_id.id,
                'line_ids': [
                    (0, 0, {
                        'name': 'تحويل من المحفظة%s' % (
                            ' - %s' % transfer.reference
                            if transfer.reference else ''),
                        'account_id': dest_account.id,
                        'debit': transfer.amount,
                        'credit': 0.0,
                    }),
                    (0, 0, {
                        'name': 'تحويل من المحفظة%s' % (
                            ' - %s' % transfer.reference
                            if transfer.reference else ''),
                        'account_id': wallet_account.id,
                        'debit': 0.0,
                        'credit': transfer.amount,
                    }),
                ],
            })
            move.action_post()
            transfer.write({
                'state': 'posted',
                'journal_entry_id': move.id,
            })
        return self.action_view_journal_entry()

    def action_reverse(self):
        """عكس التحويل: عكس القيد المحاسبي وإلغاؤه، فيعود المبلغ
        إلى رصيد المحفظة."""
        for transfer in self:
            if transfer.state != 'posted' or not transfer.journal_entry_id:
                raise UserError('لا يوجد تحويل مرحّل لعكسه.')
            move = transfer.journal_entry_id
            move._reverse_moves([{
                'date': fields.Date.context_today(self),
                'ref': 'عكس %s' % (move.ref or move.name),
            }], cancel=True)
            transfer.write({'state': 'cancel'})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'تم عكس التحويل',
                'message': 'عُكس القيد المحاسبي وعاد المبلغ إلى رصيد المحفظة.',
                'type': 'success',
            },
        }

    def action_view_journal_entry(self):
        self.ensure_one()
        if not self.journal_entry_id:
            raise UserError('لا يوجد قيد محاسبي لهذا التحويل بعد.')
        return {
            'type': 'ir.actions.act_window',
            'name': 'القيد المحاسبي',
            'res_model': 'account.move',
            'res_id': self.journal_entry_id.id,
            'view_mode': 'form',
        }

    def unlink(self):
        for transfer in self:
            if transfer.state == 'posted':
                raise UserError(
                    'لا يمكن حذف تحويل مرحّل (القيد %s). '
                    'اعكس القيد المحاسبي أولاً من زر "عكس القيد" '
                    'ثم احذف التحويل.'
                    % (transfer.journal_entry_id.name or ''))
        return super().unlink()
