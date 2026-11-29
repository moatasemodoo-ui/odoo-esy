# -*- coding: utf-8 -*-
"""Post-install hook for esy_saas.

Populates the shipped default plans' allowed modules by searching
``ir.module.module`` by technical name. This is done in Python — NOT
in the data file — because the external IDs of modules
(``<module>.module_<module>``) are not guaranteed to exist in every
database: a data-file ``ref()`` to a missing xmlid aborts the whole
install with "External ID not found in the system". Searching by
technical name is robust: a module that is not in the addons path is
simply skipped (and logged), and the install continues.

Only touches plans whose allowed modules are still empty, so an
owner edit is never overwritten.
"""
import logging

_logger = logging.getLogger(__name__)

# Default allowed modules per plan code. Technical names only.
# (The same lists that used to live in data/plan_data.xml.)
_PLAN_MODULES = {
    'basic': [
        'sale', 'account', 'stock', 'crm', 'flousflow_whatsapp',
    ],
    'standard': [
        'sale', 'account', 'stock', 'crm', 'mrp', 'purchase', 'hr',
        'project', 'flousflow_whatsapp', 'flousflow_accounting',
        'flousflow_zatca',
    ],
    'premium': [
        'sale', 'account', 'stock', 'crm', 'mrp', 'purchase', 'hr',
        'project', 'point_of_sale', 'flousflow_whatsapp',
        'flousflow_whatsapp_meta', 'flousflow_accounting',
        'flousflow_zatca', 'esy_sale_contract', 'esy_helpdesk',
        'esy_signature', 'esy_home_search', 'esy_home_fullscreen',
        'esy_theme_bright', 'esy_root_redirect', 'esy_ai_assistant',
    ],
}


def post_init_hook(env):
    """Fill allowed_module_ids of the shipped default plans.

    One failing plan never aborts the whole install: each plan is
    filled inside its own try/except and a failure is logged.
    """
    Plan = env['esy.saas.plan']
    Module = env['ir.module.module']
    for code, names in _PLAN_MODULES.items():
        try:
            plan = Plan.search([('code', '=', code)], limit=1)
            if not plan:
                _logger.warning(
                    "esy_saas: default plan %r not found, skipped", code)
                continue
            if plan.allowed_module_ids:
                continue
            modules = Module.search([('name', 'in', names)])
            found = set(modules.mapped('name'))
            missing = [n for n in names if n not in found]
            if missing:
                _logger.warning(
                    "esy_saas: plan %r: modules not in addons path, "
                    "skipped: %s",
                    code, ", ".join(missing),
                )
            if modules:
                plan.allowed_module_ids = [(6, 0, modules.ids)]
        except Exception:
            _logger.exception(
                "esy_saas: failed to fill allowed modules of plan %r; "
                "the plan keeps an empty module list.", code)
