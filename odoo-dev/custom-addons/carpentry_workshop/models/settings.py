from odoo import fields, models


class CarpentrySettings(models.TransientModel):
    _inherit = 'res.config.settings'

    carpentry_warehouse_id = fields.Many2one(
        'stock.warehouse', 'مستودع المنجرة',
        config_parameter='carpentry_workshop.warehouse_id',
        help='المستودع الواحد الذي تُصرف منه كل خامات المنجرة '
             'وتُنقَل إليه المنتجات الجاهزة وتُسلَّم منه للعميل.')
    carpentry_journal_id = fields.Many2one(
        'account.journal', 'يومية المنجرة',
        config_parameter='carpentry_workshop.journal_id',
        domain=[('type', 'in', ('bank', 'cash'))],
        help='اليومية المحاسبية التي تُرحَّل فيها دفعات عملاء المنجرة '
             '(سندات قبض). تظهر في لوحة البنوك والصناديق في المحاسبة.')
    carpentry_wallet_journal_id = fields.Many2one(
        'account.journal', 'يومية المحفظة',
        config_parameter='carpentry_workshop.wallet_journal_id',
        domain=[('type', 'in', ('bank', 'cash'))],
        help='اليومية المحاسبية التي تُرحَّل فيها دفعات المحافظ '
             'الإلكترونية على طلبات المنجرة. تظهر في لوحة البنوك '
             'والصناديق في المحاسبة.')

    def action_ensure_carpentry_journal(self):
        """التأكد من وجود يومية المنجرة (إنشاؤها إن غابت)
        وعرضها في الحقل."""
        journal = self.env['carpentry.order.payment'] \
            ._ensure_carpentry_journal()
        self.carpentry_journal_id = journal.id
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'يومية المنجرة جاهزة',
                'message': 'اليومية "%s" موجودة ومعرّفها محفوظ في الإعدادات.'
                           % journal.display_name,
                'type': 'success',
            },
        }

    def action_ensure_wallet_journal(self):
        """التأكد من وجود يومية المحفظة (إنشاؤها إن غابت)
        وعرضها في الحقل."""
        journal = self.env['carpentry.order.payment'] \
            ._ensure_wallet_journal()
        self.carpentry_wallet_journal_id = journal.id
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'يومية المحفظة جاهزة',
                'message': 'اليومية "%s" موجودة ومعرّفها محفوظ في الإعدادات.'
                           % journal.display_name,
                'type': 'success',
            },
        }
