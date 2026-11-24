# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class StockInventoryTeam(models.Model):
    _name = 'stock.inventory.count.pro.team'
    _description = 'Inventory Count Team'
    _order = 'name'

    name = fields.Char(string='اسم الفريق', required=True)
    leader_id = fields.Many2one('res.users', string='رئيس الفريق', default=lambda self: self.env.user)
    member_ids = fields.Many2many('res.users', string='أعضاء الفريق')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company, required=True)


class StockInventoryCount(models.Model):
    _name = 'stock.inventory.count.pro'
    _description = 'Warehouse Inventory Count'
    _order = 'id desc'

    name = fields.Char(string='رقم الجرد', required=True, copy=False, default=lambda self: _('New'))
    date = fields.Date(string='تاريخ الجرد', required=True, default=fields.Date.context_today)
    warehouse_id = fields.Many2one('stock.warehouse', string='المستودع', required=True,
                                    default=lambda self: self.env['stock.warehouse'].search([
                                        ('company_id', '=', self.env.company.id)
                                    ], limit=1))
    team_id = fields.Many2one('stock.inventory.count.pro.team', string='فريق الجرد', required=True,
                              domain="[('company_id', '=', company_id)]")
    team_member_ids = fields.Many2many(
        'res.users', string='أعضاء الفريق', related='team_id.member_ids', readonly=True,
    )
    company_id = fields.Many2one('res.company', string='الشركة', required=True,
                                 default=lambda self: self.env.company)
    selection_mode = fields.Selection([
        ('manual', 'اختيار المنتجات يدويًا'),
        ('automatic', 'إضافة منتجات المستودع تلقائيًا'),
    ], string='طريقة اختيار المنتجات', required=True, default='manual')
    note = fields.Text(string='البيان')
    line_ids = fields.One2many('stock.inventory.count.pro.line', 'count_id', string='بنود الجرد', copy=True)
    state = fields.Selection([
        ('draft', 'مسودة'),
        ('confirmed', 'قيد التنفيذ'),
        ('done', 'تم الاعتماد'),
        ('cancel', 'ملغي'),
    ], string='الحالة', default='draft', required=True)
    line_count = fields.Integer(compute='_compute_line_count', string='عدد المنتجات')

    @api.depends('line_ids')
    def _compute_line_count(self):
        for record in self:
            record.line_count = len(record.line_ids)

    @api.onchange('selection_mode', 'warehouse_id')
    def _onchange_selection_mode(self):
        if self.selection_mode == 'automatic' and self.warehouse_id and not self.line_ids:
            self._fill_automatic_lines()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('stock.inventory.count.pro') or _('New')
        return super().create(vals_list)

    def _warehouse_quants(self):
        self.ensure_one()
        location = self.warehouse_id.view_location_id
        return self.env['stock.quant'].search([
            ('company_id', '=', self.company_id.id),
            ('location_id', 'child_of', location.id),
            ('product_id.type', '=', 'product'),
            '|', ('quantity', '!=', 0), ('reserved_quantity', '!=', 0),
        ], order='product_id, location_id')

    def _fill_automatic_lines(self):
        self.ensure_one()
        if not self.warehouse_id:
            return
        grouped = {}
        for quant in self._warehouse_quants():
            key = quant.product_id.id
            grouped.setdefault(key, {
                'product_id': quant.product_id.id,
                'uom_id': quant.product_uom_id.id,
                'theoretical_qty': 0.0,
                'actual_qty': 0.0,
            })
            grouped[key]['theoretical_qty'] += quant.quantity
        self.line_ids = [(5, 0, 0)] + [(0, 0, values) for values in grouped.values()]

    def action_load_products(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_('يمكن تحميل المنتجات في حالة المسودة فقط.'))
            if record.selection_mode != 'automatic':
                raise UserError(_('اختر طريقة الإضافة التلقائية أولًا.'))
            record._fill_automatic_lines()
        return True

    def action_confirm(self):
        for record in self:
            if not record.line_ids:
                raise UserError(_('أضف منتجًا واحدًا على الأقل قبل بدء الجرد.'))
            record.state = 'confirmed'
        return True

    def action_apply(self):
        Quant = self.env['stock.quant']
        for record in self:
            if not self.env.user.has_group('stock.group_stock_manager'):
                raise UserError(_('اعتماد الجرد متاح لمدير المخزون فقط.'))
            if record.state != 'confirmed':
                raise UserError(_('يجب تأكيد الجرد قبل الاعتماد.'))
            location = record.warehouse_id.view_location_id
            for line in record.line_ids:
                quants = Quant.search([
                    ('company_id', '=', record.company_id.id),
                    ('location_id', 'child_of', location.id),
                    ('product_id', '=', line.product_id.id),
                ])
                if not quants:
                    quant = Quant._gather(line.product_id, location, strict=False)[:1]
                    quants = quant
                if not quants:
                    raise UserError(_('تعذر إنشاء كمية للمستودع للمنتج: %s') % line.product_id.display_name)
                target = quants[:1]
                target.inventory_quantity = line.actual_qty
                target.inventory_date = record.date
                target.action_apply_inventory()
                line.applied_qty = line.actual_qty
            record.state = 'done'
        return True

    def action_print_report(self):
        self.ensure_one()
        return self.env.ref(
            'stock_inventory_count_pro.action_inventory_count_report'
        ).report_action(self)

    def action_cancel(self):
        self.write({'state': 'cancel'})
        return True

    def action_reset_draft(self):
        self.write({'state': 'draft'})
        return True


class StockInventoryCountLine(models.Model):
    _name = 'stock.inventory.count.pro.line'
    _description = 'Warehouse Inventory Count Line'
    _order = 'product_id'

    count_id = fields.Many2one('stock.inventory.count.pro', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', string='المنتج', required=True,
                                 domain="[('type', '=', 'product')]")
    uom_id = fields.Many2one('uom.uom', string='وحدة القياس', related='product_id.uom_id', readonly=True)
    theoretical_qty = fields.Float(string='الكمية الدفترية', digits='Product Unit of Measure')
    actual_qty = fields.Float(string='الكمية الفعلية', digits='Product Unit of Measure')
    difference_qty = fields.Float(string='الفرق', compute='_compute_difference', store=True,
                                  digits='Product Unit of Measure')
    applied_qty = fields.Float(string='الكمية المعتمدة', digits='Product Unit of Measure', readonly=True)
    note = fields.Char(string='ملاحظة')

    @api.depends('theoretical_qty', 'actual_qty')
    def _compute_difference(self):
        for line in self:
            line.difference_qty = line.actual_qty - line.theoretical_qty

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id and self.count_id.warehouse_id:
            quants = self.env['stock.quant'].search([
                ('company_id', '=', self.count_id.company_id.id),
                ('location_id', 'child_of', self.count_id.warehouse_id.view_location_id.id),
                ('product_id', '=', self.product_id.id),
            ])
            self.theoretical_qty = sum(quants.mapped('quantity'))
            self.actual_qty = self.theoretical_qty

    @api.constrains('actual_qty')
    def _check_actual_qty(self):
        for line in self:
            if line.actual_qty < 0:
                raise ValidationError(_('لا يمكن أن تكون الكمية الفعلية سالبة.'))
