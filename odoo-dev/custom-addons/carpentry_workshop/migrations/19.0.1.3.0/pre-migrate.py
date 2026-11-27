"""ترحيل 19.0.1.3.0: إعادة تسمية نموذج الدفعات
carpentry.payment -> carpentry.order.payment مع الحفاظ على البيانات.

- إعادة تسمية الجدول carpentry_payment -> carpentry_order_payment
- إعادة تسمية العمود method -> payment_method
- تحويل العمود amount من double precision إلى numeric (نوع حقل Monetary)
كل خطوة محمية بفحص الوجود أولاً، فالسكربت آمن عند إعادة تشغيله.
"""


def _table_exists(cr, name):
    cr.execute("SELECT to_regclass(%s)", ('public.' + name,))
    return bool(cr.fetchone()[0])


def _column_exists(cr, table, column):
    cr.execute(
        "SELECT 1 FROM information_schema.columns "
        "WHERE table_name = %s AND column_name = %s",
        (table, column))
    return bool(cr.fetchone())


def migrate(cr, version):
    if _table_exists(cr, 'carpentry_payment') and not _table_exists(
            cr, 'carpentry_order_payment'):
        cr.execute(
            'ALTER TABLE carpentry_payment '
            'RENAME TO carpentry_order_payment')
    if _table_exists(cr, 'carpentry_order_payment'):
        if _column_exists(cr, 'carpentry_order_payment', 'method') \
                and not _column_exists(
                    cr, 'carpentry_order_payment', 'payment_method'):
            cr.execute(
                'ALTER TABLE carpentry_order_payment '
                'RENAME COLUMN method TO payment_method')
        if _column_exists(cr, 'carpentry_order_payment', 'amount'):
            cr.execute(
                "SELECT data_type FROM information_schema.columns "
                "WHERE table_name = 'carpentry_order_payment' "
                "AND column_name = 'amount'")
            row = cr.fetchone()
            if row and row[0] == 'double precision':
                cr.execute(
                    'ALTER TABLE carpentry_order_payment '
                    'ALTER COLUMN amount TYPE numeric USING amount::numeric')
