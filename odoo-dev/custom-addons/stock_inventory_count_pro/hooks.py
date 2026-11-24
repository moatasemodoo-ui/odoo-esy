# -*- coding: utf-8 -*-

from odoo.tools.convert import convert_file


_XML_FILES = (
    'data/sequence.xml',
    'views/inventory_count_report_template.xml',
    'views/inventory_count_report_action.xml',
    'views/inventory_count_views.xml',
    'views/inventory_count_menus.xml',
)


def post_init_hook(env):
    """Load model-dependent data after the Python models are registered."""
    module = 'stock_inventory_count_pro'
    idref = {}
    for filename in _XML_FILES:
        convert_file(env, module, filename, idref, mode='init', noupdate=False)

    access_model = env['ir.model.access'].sudo()
    stock_user = env.ref('stock.group_stock_user', raise_if_not_found=False)
    stock_manager = env.ref('stock.group_stock_manager', raise_if_not_found=False)
    acl_values = [
        ('inventory.count.user', 'stock.inventory.count.pro', stock_user),
        ('inventory.count.line.user', 'stock.inventory.count.pro.line', stock_user),
        ('inventory.count.team.user', 'stock.inventory.count.pro.team', stock_user),
    ]
    for name, model_name, group in acl_values:
        if not group:
            continue
        model = env['ir.model']._get(model_name)
        if not model:
            continue
        exists = access_model.search([
            ('model_id', '=', model.id),
            ('group_id', '=', group.id),
        ], limit=1)
        if not exists:
            access_model.create({
                'name': name,
                'model_id': model.id,
                'group_id': group.id,
                'perm_read': True,
                'perm_write': True,
                'perm_create': True,
                'perm_unlink': False,
            })

    if stock_manager:
        model = env['ir.model']._get('stock.inventory.count.pro.team')
        if model:
            exists = access_model.search([
                ('model_id', '=', model.id),
                ('group_id', '=', stock_manager.id),
            ], limit=1)
            if not exists:
                access_model.create({
                    'name': 'inventory.count.team.manager',
                    'model_id': model.id,
                    'group_id': stock_manager.id,
                    'perm_read': True,
                    'perm_write': True,
                    'perm_create': True,
                    'perm_unlink': True,
                })
