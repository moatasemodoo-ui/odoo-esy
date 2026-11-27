from odoo import api, fields, models
from odoo.exceptions import ValidationError


class CarpentryMaterial(models.Model):
    _name = 'carpentry.material'
    _description = 'خامة'
    _order = 'name'

    name = fields.Char('الخامة', required=True)
    product_id = fields.Many2one(
        'product.product', 'منتج المخزون',
        domain=[('is_storable', '=', True)],
        help='منتج أودو المرتبط بهذه الخامة (مخزّن فقط، لأن غير المخزّن '
             'لا تتحرك كمياته في المخزون). عند ربطه، استهلاك الخامة '
             'في طلب (عند بدء الإنتاج) يخصم الكمية فعلياً من مخزون أودو، '
             'وإلغاء الطلب يعيدها. الخامة بلا منتج مرتبط تكتفي بمخزون '
             'المنجرة الداخلي.')
    unit = fields.Char('الوحدة', default='قطعة')
    cost = fields.Float('تكلفة الوحدة')
    min_qty = fields.Float('الحد الأدنى')
    move_ids = fields.One2many('carpentry.material.move', 'material_id', 'الحركات')
    qty_available = fields.Float('المتوفر', compute='_compute_qty', store=True)
    low_stock = fields.Boolean('مخزون منخفض', compute='_compute_qty', store=True)
    active = fields.Boolean('نشط', default=True)

    @api.depends('move_ids.qty', 'move_ids.move_type', 'min_qty')
    def _compute_qty(self):
        for mat in self:
            total = 0.0
            for move in mat.move_ids:
                total += move.qty if move.move_type == 'in' else -move.qty
            mat.qty_available = total
            mat.low_stock = mat.min_qty > 0 and total <= mat.min_qty

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            if not self.cost:
                self.cost = self.product_id.standard_price
            if not self.unit:
                self.unit = self.product_id.uom_id.name


class CarpentryMaterialMove(models.Model):
    _name = 'carpentry.material.move'
    _description = 'حركة مخزون'
    _order = 'date desc, id desc'

    material_id = fields.Many2one('carpentry.material', 'الخامة', required=True, ondelete='cascade')
    date = fields.Date('التاريخ', default=fields.Date.context_today, required=True)
    move_type = fields.Selection([('in', 'وارد (شراء)'), ('out', 'صادر (استهلاك)')],
                                 'النوع', default='in', required=True)
    qty = fields.Float('الكمية', required=True)
    order_id = fields.Many2one('carpentry.order', 'الطلب')
    note = fields.Char('ملاحظة')

    @api.constrains('qty')
    def _check_qty(self):
        for move in self:
            if move.qty <= 0:
                raise ValidationError('كمية حركة المخزون يجب أن تكون أكبر من صفر.')


class CarpentryOrderMaterial(models.Model):
    _name = 'carpentry.order.material'
    _description = 'خامة مستخدمة في طلب'

    order_id = fields.Many2one('carpentry.order', required=True, ondelete='cascade')
    material_id = fields.Many2one('carpentry.material', 'الخامة', required=True)
    qty = fields.Float('الكمية', default=1.0)
    unit = fields.Char(related='material_id.unit', string='الوحدة')
    cost = fields.Float(related='material_id.cost', string='التكلفة')
    subtotal = fields.Float('المجموع', compute='_compute_subtotal')
    consumed = fields.Boolean('خُصمت من المخزون', readonly=True, copy=False)

    @api.depends('qty', 'cost')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.qty * line.cost
