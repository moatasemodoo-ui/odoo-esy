from . import models


def post_init_hook(env):
    """بعد التثبيت/الترقية: ثبّت مستودع المنجرة في الإعدادات وتأكد من
    وجود يومية المنجرة المحاسبية (تُنشأ إن لم تكن موجودة)، ويومية
    المحفظة وحسابها الإلكتروني المستقل."""
    wh = env.ref('carpentry_workshop.carpentry_warehouse',
                 raise_if_not_found=False)
    if wh:
        env['ir.config_parameter'].sudo().set_param(
            'carpentry_workshop.warehouse_id', wh.id)
    env['carpentry.order.payment']._ensure_carpentry_journal()
    env['carpentry.order.payment']._ensure_wallet_journal()
    env['carpentry.order.payment']._ensure_wallet_account()
