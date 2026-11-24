from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare


class WarehousePhysicalCount(models.Model):
    _name = 'warehouse.physical.count'
    _description = 'Warehouse Physical Count'
    _order = 'count_date desc, id desc'

    name = fields.Char(string='رقم الجرد', required=True, copy=False, default='جديد', readonly=True)
    warehouse_id = fields.Many2one('stock.warehouse', string='المستودع', required=True)
    team_user_ids = fields.Many2many(
        'res.users', 'warehouse_count_user_rel', 'count_id', 'user_id',
        string='أعضاء فريق الجرد'
    )
    count_date = fields.Date(string='تاريخ الجرد', required=True, default=fields.Date.context_today)
    product_load_mode = fields.Selection(
        [('auto', 'تلقائي'), ('manual', 'يدوي')],
        string='طريقة إضافة المنتجات', required=True, default='auto'
    )
    line_ids = fields.One2many('warehouse.physical.count.line', 'count_id', string='بنود الجرد')
    state = fields.Selection(
        [('draft', 'مسودة'), ('counted', 'جاهز للاعتماد'), ('approved', 'معتمد')],
        string='الحالة', default='draft', required=True, copy=False
    )
    approved_by = fields.Many2one('res.users', string='اعتمد بواسطة', readonly=True, copy=False)
    approved_at = fields.Datetime(string='تاريخ الاعتماد', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'جديد') == 'جديد':
                vals['name'] = self.env['ir.sequence'].next_by_code('warehouse.physical.count') or 'جديد'
        return super().create(vals_list)

    def write(self, vals):
        for rec in self:
            if rec.state == 'approved' and any(k in vals for k in ('warehouse_id', 'team_user_ids', 'count_date', 'product_load_mode', 'line_ids')):
                raise UserError(_('لا يمكن تعديل كشف جرد معتمد.'))
        return super().write(vals)

    def unlink(self):
        if any(rec.state == 'approved' for rec in self):
            raise UserError(_('لا يمكن حذف كشف جرد معتمد.'))
        return super().unlink()

    def _get_warehouse_locations(self):
        self.ensure_one()
        root = self.warehouse_id.lot_stock_id
        if not root:
            raise UserError(_('لم يتم إعداد موقع المخزون الرئيسي لهذا المستودع.'))
        return self.env['stock.location'].search([
            ('id', 'child_of', root.id),
            ('usage', '=', 'internal'),
            ('company_id', 'in', [False, self.warehouse_id.company_id.id]),
        ])

    def action_load_products(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('يمكن تحميل المنتجات في حالة المسودة فقط.'))
            if not rec.warehouse_id:
                raise UserError(_('يرجى اختيار المستودع أولاً.'))
            if rec.product_load_mode != 'auto':
                raise UserError(_('اختر الوضع التلقائي لتحميل الأصناف، أو أضف الأصناف يدوياً من جدول البنود.'))
            if rec.line_ids:
                raise UserError(_('توجد منتجات مضافة بالفعل. احذف البنود الحالية قبل إعادة التحميل.'))
            locations = rec._get_warehouse_locations()
            quants = self.env['stock.quant'].search([
                ('location_id', 'in', locations.ids),
                ('quantity', '!=', 0),
                ('product_id.is_storable', '=', True),
            ])
            products = quants.mapped('product_id').filtered(lambda p: p.active).sorted('display_name')
            if not products:
                raise UserError(_('لا توجد أصناف لها رصيد في المواقع الداخلية لهذا المستودع.'))
            rec.line_ids = [(0, 0, {'product_id': product.id}) for product in products]
        return True

    def action_mark_counted(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('هذا الكشف ليس في حالة المسودة.'))
            if not rec.warehouse_id:
                raise UserError(_('يرجى اختيار المستودع.'))
            if not rec.line_ids:
                raise UserError(_('أضف المنتجات قبل إنهاء الجرد.'))
            if any(line.actual_qty < 0 for line in rec.line_ids):
                raise UserError(_('لا يمكن إدخال كمية فعلية سالبة.'))
            rec.state = 'counted'
        return True

    def _apply_product_count(self, line, locations):
        """Apply one total warehouse count while retaining each existing internal bin.

        Shortages are deducted from existing positive quants across the warehouse locations.
        Surpluses are added to the warehouse's main stock location.
        """
        Quant = self.env['stock.quant'].with_company(self.warehouse_id.company_id)
        product = line.product_id
        quants = Quant.search([
            ('product_id', '=', product.id),
            ('location_id', 'in', locations.ids),
            ('company_id', '=', self.warehouse_id.company_id.id),
        ])
        system_qty = sum(quants.mapped('quantity'))
        rounding = product.uom_id.rounding
        difference = line.actual_qty - system_qty
        if float_compare(difference, 0.0, precision_rounding=rounding) == 0:
            return Quant.browse()

        to_apply = Quant.browse()
        inventory_context = {'inventory_mode': True, 'allowed_company_ids': [self.warehouse_id.company_id.id]}
        if difference < 0:
            shortage = -difference
            # Consume the shortage from the warehouse's current positive quant balances.
            for quant in quants.sorted(lambda q: (q.location_id.complete_name, q.id)):
                if float_compare(shortage, 0.0, precision_rounding=rounding) <= 0:
                    break
                available = max(quant.quantity, 0.0)
                if float_compare(available, 0.0, precision_rounding=rounding) <= 0:
                    continue
                reduction = min(available, shortage)
                new_count = quant.quantity - reduction
                quant.with_context(**inventory_context).write({'inventory_quantity': new_count})
                to_apply |= quant
                shortage -= reduction
            if float_compare(shortage, 0.0, precision_rounding=rounding) > 0:
                raise UserError(_('تعذر معالجة العجز للصنف %s بسبب عدم كفاية أرصدة المواقع الداخلية.') % product.display_name)
        else:
            main_location = self.warehouse_id.lot_stock_id
            target_quant = quants.filtered(lambda q: q.location_id == main_location)[:1]
            if target_quant:
                target_quant.with_context(**inventory_context).write({'inventory_quantity': target_quant.quantity + difference})
            else:
                target_quant = Quant.with_context(**inventory_context).create({
                    'product_id': product.id,
                    'location_id': main_location.id,
                    'company_id': self.warehouse_id.company_id.id,
                    'inventory_quantity': difference,
                })
            to_apply |= target_quant
        return to_apply

    def action_approve(self):
        for rec in self:
            if rec.state != 'counted':
                raise UserError(_('يجب إنهاء إدخال الكميات أولاً.'))
            if not rec.line_ids:
                raise UserError(_('لا توجد بنود لاعتمادها.'))
            if len(rec.line_ids.mapped('product_id')) != len(rec.line_ids):
                raise ValidationError(_('يوجد صنف مكرر في كشف الجرد.'))
            locations = rec._get_warehouse_locations()
            quants_to_apply = self.env['stock.quant']
            for line in rec.line_ids:
                quants_to_apply |= rec._apply_product_count(line, locations)
            if quants_to_apply:
                quants_to_apply.with_context(
                    inventory_mode=True,
                    allowed_company_ids=[rec.warehouse_id.company_id.id],
                ).action_apply_inventory()
            rec.write({
                'state': 'approved',
                'approved_by': self.env.user.id,
                'approved_at': fields.Datetime.now(),
            })
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('تم اعتماد الجرد'),
                'message': _('تم تطبيق الكميات الفعلية على مخزون المستودع من خلال تسوية المخزون في Odoo.'),
                'type': 'success',
                'sticky': False,
            },
        }

    def action_reset_draft(self):
        for rec in self:
            if rec.state == 'approved':
                raise UserError(_('لا يمكن إعادة كشف معتمد إلى المسودة. أنشئ كشف جرد جديداً عند الحاجة.'))
            rec.state = 'draft'


class WarehousePhysicalCountLine(models.Model):
    _name = 'warehouse.physical.count.line'
    _description = 'Warehouse Physical Count Line'
    _order = 'id'

    count_id = fields.Many2one('warehouse.physical.count', required=True, ondelete='cascade')
    product_id = fields.Many2one(
        'product.product', string='اسم المنتج', required=True,
        domain=[('is_storable', '=', True)],
    )
    actual_qty = fields.Float(
        string='الكمية الفعلية', digits='Product Unit of Measure',
        default=0.0, required=True,
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            count = self.env['warehouse.physical.count'].browse(vals.get('count_id'))
            if count and count.state != 'draft':
                raise UserError(_('لا يمكن إضافة منتجات بعد إنهاء إدخال الكميات.'))
        return super().create(vals_list)

    def write(self, vals):
        if any(line.count_id.state != 'draft' for line in self):
            raise UserError(_('لا يمكن تعديل بنود الجرد بعد إنهاء إدخال الكميات.'))
        return super().write(vals)

    def unlink(self):
        if any(line.count_id.state != 'draft' for line in self):
            raise UserError(_('لا يمكن حذف بنود الجرد بعد إنهاء إدخال الكميات.'))
        return super().unlink()

    @api.constrains('product_id', 'count_id')
    def _check_product_unique(self):
        for line in self:
            duplicate = self.search_count([
                ('id', '!=', line.id),
                ('count_id', '=', line.count_id.id),
                ('product_id', '=', line.product_id.id),
            ])
            if duplicate:
                raise ValidationError(_('لا يمكن تكرار المنتج في كشف الجرد نفسه.'))
