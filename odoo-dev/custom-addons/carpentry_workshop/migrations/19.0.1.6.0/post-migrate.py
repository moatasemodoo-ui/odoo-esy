"""ترحيل 19.0.1.6.0 (يعمل مرة واحدة عند الترقية).

1) إعادة حساب المدفوع/المتبقي/الإجمالي المخزّنة لكل طلبات المنجرة
   ومخزون الخامات: القيمة المخزّنة في طلب MNJ/2026/0014 (مدفوع 100)
   قديمة من ترحيل إعادة تسمية نموذج الدفعات (دفعته الوحيدة مسودة،
   فالصحيح مدفوع 0)؛ إعادة الحساب تصحّحها دون مساس بالبيانات.
2) إنشاء حساب «محفظة إلكترونية» المستقل وضبطه حساباً افتراضياً
   ليومية المحفظة (بدل حساب البنك).
3) تصحيح دفعات المحفظة المرحّلة سابقاً التي دُينت لحساب البنك
   (قيد WALLE/2026/00001 بمبلغ 200): قيد تصحيح مُرحَّل واحد
   ينقل مجموعها من البنك إلى حساب المحفظة، حتى يبدأ رصيد
   المحفظة صحيحاً قبل أي تحويل. لا يتكرر أبداً (يُفحص وجود قيد
   تصحيح بنفس المرجع أولاً).
كل خطوة محمية بفحص الوجود أولاً، فالسكربت آمن عند إعادة تشغيله.
ملاحظة: سكربتات الترحيل في أودو 19 تستلم (cr, version) لا (env, version).
"""

CORRECTION_REF = 'تصحيح رصيد المحفظة'

from odoo import api, fields, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    Payment = env['carpentry.order.payment']

    # 1) إعادة حساب المبالغ المخزّنة (الطلبات والخامات)
    orders = env['carpentry.order'].search([])
    if orders:
        orders._compute_amounts()
    materials = env['carpentry.material'].search([])
    if materials:
        materials._compute_qty()

    # 2) حساب المحفظة + يوميتها (يُنشآن إن غابا)
    wallet_account = Payment._ensure_wallet_account()
    wallet_journal = Payment._ensure_wallet_journal()
    carpentry_journal = Payment._ensure_carpentry_journal()
    if not wallet_account or not wallet_journal or not carpentry_journal:
        return
    bank_account = carpentry_journal.default_account_id
    if not bank_account:
        return

    # 3) تصحيح دفعات المحفظة القديمة التي دُينت للبنك
    Move = env['account.move'].sudo()
    already = Move.search([
        ('journal_id', '=', wallet_journal.id),
        ('ref', '=', CORRECTION_REF),
        ('state', '=', 'posted'),
    ], limit=1)
    if already:
        return
    lines = env['account.move.line'].sudo().search([
        ('move_id.journal_id', '=', wallet_journal.id),
        ('move_id.state', '=', 'posted'),
        ('account_id', '=', bank_account.id),
        ('debit', '>', 0),
    ])
    total = sum(lines.mapped('debit'))
    if total <= 0:
        return
    move = Move.create({
        'move_type': 'entry',
        'journal_id': wallet_journal.id,
        'date': fields.Date.today(),
        'ref': CORRECTION_REF,
        'company_id': env.company.id,
        'line_ids': [
            (0, 0, {
                'name': CORRECTION_REF,
                'account_id': wallet_account.id,
                'debit': total,
                'credit': 0.0,
            }),
            (0, 0, {
                'name': CORRECTION_REF,
                'account_id': bank_account.id,
                'debit': 0.0,
                'credit': total,
            }),
        ],
    })
    move.action_post()
