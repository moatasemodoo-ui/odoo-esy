from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

CATEGORIES = [
    ('bedroom', 'غرفة نوم'),
    ('door', 'أبواب خشب'),
    ('kitchen', 'مطبخ'),
    ('wardrobe', 'دولاب'),
    ('other', 'أخرى'),
]


class CarpentryOrder(models.Model):
    _name = 'carpentry.order'
    _description = 'طلب منجرة'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'delivery_date, id desc'

    name = fields.Char('الرقم', default='جديد', copy=False, readonly=True)
    partner_id = fields.Many2one('res.partner', 'العميل', required=True, tracking=True)
    phone = fields.Char(related='partner_id.phone', string='الهاتف', readonly=True)
    category = fields.Selection(CATEGORIES, 'نوع الطلب', default='bedroom', tracking=True)
    booking_date = fields.Date('تاريخ الحجز', default=fields.Date.context_today, tracking=True)
    production_start = fields.Date('بدء الإنتاج', tracking=True)
    delivery_date = fields.Date('تاريخ التسليم', tracking=True)
    suggested_start = fields.Date('البدء المقترح', compute='_compute_suggested_start')
    state = fields.Selection([
        ('draft', 'مسودة'),
        ('booked', 'محجوز'),
        ('confirmed', 'مؤكد'),
        ('in_production', 'قيد الإنتاج'),
        ('ready', 'جاهز للتسليم'),
        ('delivered', 'تم التسليم'),
        ('cancel', 'ملغي'),
    ], 'الحالة', default='draft', tracking=True, copy=False)
    line_ids = fields.One2many('carpentry.order.line', 'order_id', 'البنود', copy=True)
    material_ids = fields.One2many('carpentry.order.material', 'order_id', 'الخامات', copy=True)
    task_ids = fields.One2many('carpentry.task', 'order_id', 'خطة الإنتاج')
    payment_ids = fields.One2many('carpentry.payment', 'order_id', 'الدفعات')
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    currency_id = fields.Many2one(
        'res.currency', default=lambda s: s.env.company.currency_id)
    amount_total = fields.Monetary('الإجمالي', compute='_compute_amounts', store=True)
    amount_paid = fields.Monetary('المدفوع', compute='_compute_amounts', store=True)
    balance = fields.Monetary('المتبقي', compute='_compute_amounts', store=True)
    deposit_required = fields.Monetary('العربون المطلوب')
    material_cost = fields.Monetary('تكلفة الخامات', compute='_compute_costs')
    labor_cost = fields.Monetary('تكلفة العمالة', compute='_compute_costs')
    profit = fields.Monetary('الربح التقريبي', compute='_compute_costs')
    notes = fields.Text('ملاحظات')
    is_late = fields.Boolean('متأخر', compute='_compute_is_late', store=True)
    plan_end = fields.Date('نهاية الخطة', compute='_compute_is_late', store=True)
    has_conflict = fields.Boolean('تزاحم عمال', compute='_compute_has_conflict')

    @api.depends('line_ids.subtotal', 'payment_ids.amount')
    def _compute_amounts(self):
        for order in self:
            total = sum(order.line_ids.mapped('subtotal'))
            paid = sum(order.payment_ids.mapped('amount'))
            order.amount_total = total
            order.amount_paid = paid
            order.balance = total - paid

    @api.depends('line_ids.subtotal', 'material_ids.subtotal', 'task_ids.wage')
    def _compute_costs(self):
        for order in self:
            order.material_cost = sum(order.material_ids.mapped('subtotal'))
            order.labor_cost = sum(order.task_ids.mapped('wage'))
            order.profit = sum(order.line_ids.mapped('subtotal')) \
                - order.material_cost - order.labor_cost

    @api.depends('delivery_date')
    def _compute_suggested_start(self):
        cal = self.env['carpentry.calendar']
        rules = cal.get_rules()
        total = sum(max(d, 1) for d in
                    self.env['carpentry.stage'].search([]).mapped('duration_days'))
        for order in self:
            if order.delivery_date and total:
                # أيام العمل تشمل يوم التسليم نفسه، فنطرح (الإجمالي - 1)
                order.suggested_start = cal.add_working_days(
                    order.delivery_date, max(total - 1, 0), -1, rules)
            else:
                order.suggested_start = False

    @api.depends('delivery_date', 'state', 'task_ids.date_end')
    def _compute_is_late(self):
        today = fields.Date.context_today(self)
        for order in self:
            ends = [d for d in order.task_ids.mapped('date_end') if d]
            order.plan_end = max(ends) if ends else False
            late = False
            if order.delivery_date and order.state not in ('delivered', 'cancel'):
                if order.delivery_date < today:
                    late = True
                elif order.plan_end and order.plan_end > order.delivery_date:
                    late = True
            order.is_late = late

    @api.depends('task_ids.worker_id', 'task_ids.date_start',
                 'task_ids.date_end', 'task_ids.state')
    def _compute_has_conflict(self):
        for order in self:
            order.has_conflict = any(order.task_ids.mapped('conflict'))

    @api.constrains('booking_date', 'delivery_date')
    def _check_dates(self):
        for order in self:
            if order.booking_date and order.delivery_date \
                    and order.delivery_date < order.booking_date:
                raise ValidationError('تاريخ التسليم لا يمكن أن يسبق تاريخ الحجز.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'جديد') == 'جديد':
                vals['name'] = self.env['ir.sequence'].next_by_code('carpentry.order') or 'جديد'
        return super().create(vals_list)

    # ----- الأزرار -----
    def action_book(self):
        for order in self:
            if not order.delivery_date:
                raise UserError('حدّد تاريخ التسليم قبل الحجز.')
        self.write({'state': 'booked'})

    def action_confirm(self):
        for order in self:
            if not order.delivery_date:
                raise UserError('حدّد تاريخ التسليم قبل التأكيد.')
            if not order.line_ids:
                raise UserError('أضف بنداً واحداً على الأقل.')
        self.write({'state': 'confirmed'})

    def action_start(self):
        for order in self:
            if order.state != 'confirmed':
                raise UserError('لا يمكن بدء الإنتاج إلا بعد تأكيد الطلب.')
            if not order.task_ids:
                order.action_generate_plan()
        self._consume_materials()
        self.write({'state': 'in_production'})

    @api.model
    def _cron_refresh_late(self):
        """تحديث يومي لحقل المتأخر: التاريخ يمر دون تعديل الطلب،
        والحقل المخزّن لا يعيد حساب نفسه وحده."""
        orders = self.search([('state', 'not in', ('delivered', 'cancel'))])
        if orders:
            orders._compute_is_late()

    def action_ready(self):
        for order in self:
            if order.state != 'in_production':
                raise UserError('لا يمكن اعتبار الطلب جاهزاً إلا وهو قيد الإنتاج.')
        self.write({'state': 'ready'})

    def action_deliver(self):
        for order in self:
            if order.state != 'ready':
                raise UserError('لا يمكن تسليم الطلب إلا بعد أن يصبح جاهزاً للتسليم.')
        self.write({'state': 'delivered'})

    def action_cancel(self):
        for order in self:
            if order.state in ('delivered', 'cancel'):
                raise UserError('لا يمكن إلغاء طلب تم تسليمه أو ملغي أصلاً.')
        self._return_materials()
        self.write({'state': 'cancel'})

    def action_draft(self):
        for order in self:
            if order.state != 'cancel':
                raise UserError('لا يمكن إعادة الطلب إلى مسودة إلا من حالة ملغي.')
        self.write({'state': 'draft'})

    def action_use_suggested_start(self):
        for order in self:
            if order.suggested_start:
                order.production_start = order.suggested_start

    def _consume_materials(self):
        Move = self.env['carpentry.material.move']
        for order in self:
            # المتوفر الفعلي لكل خامة، مع خصم ما سنستهلكه في هذا الطلب نفسه
            # (لأن qty_available المخزّن لا يتحدث داخل نفس المعاملة)
            remaining = {}
            for line in order.material_ids.filtered(lambda l: not l.consumed and l.qty > 0):
                mat = line.material_id
                if mat.id not in remaining:
                    remaining[mat.id] = mat.qty_available
                if line.qty > remaining[mat.id]:
                    raise UserError(
                        'الكمية المتوفرة من الخامة "%s" لا تكفي: المطلوب %s والمتوفر %s.'
                        % (mat.name, line.qty, remaining[mat.id]))
                remaining[mat.id] -= line.qty
                Move.create({
                    'material_id': mat.id,
                    'move_type': 'out',
                    'qty': line.qty,
                    'order_id': order.id,
                    'note': 'استهلاك طلب %s' % order.name,
                })
                line.consumed = True

    def _return_materials(self):
        """إرجاع الخامات المستهلكة إلى المخزون عند إلغاء الطلب."""
        Move = self.env['carpentry.material.move']
        for order in self:
            for line in order.material_ids.filtered(lambda l: l.consumed and l.qty > 0):
                Move.create({
                    'material_id': line.material_id.id,
                    'move_type': 'in',
                    'qty': line.qty,
                    'order_id': order.id,
                    'note': 'إرجاع خامات طلب ملغي %s' % order.name,
                })
                line.consumed = False

    def action_generate_plan(self):
        """توليد مهام الإنتاج بالتتابع، مع تخطي العطل الأسبوعية والإجازات."""
        Task = self.env['carpentry.task']
        cal = self.env['carpentry.calendar']
        rules = cal.get_rules()
        stages = self.env['carpentry.stage'].search([])
        for order in self:
            if not order.production_start:
                raise UserError('حدّد تاريخ بدء الإنتاج أولاً (أو استخدم البدء المقترح).')
            order.task_ids.filtered(lambda t: t.state == 'todo').unlink()
            kept = order.task_ids
            done_stage_ids = kept.mapped('stage_id').ids
            current = cal.next_working(order.production_start, 1, rules)
            kept_ends = [d for d in kept.mapped('date_end') if d]
            if kept_ends:
                nxt = cal.add_working_days(max(kept_ends), 1, 1, rules)
                current = max(current, nxt)
            vals = []
            for stage in stages:
                if stage.id in done_stage_ids:
                    continue
                end = cal.add_working_days(current, max(stage.duration_days, 1) - 1, 1, rules)
                vals.append({
                    'order_id': order.id,
                    'stage_id': stage.id,
                    'date_start': current,
                    'date_end': end,
                })
                current = cal.add_working_days(end, 1, 1, rules)
            Task.create(vals)


class CarpentryOrderLine(models.Model):
    _name = 'carpentry.order.line'
    _description = 'بند طلب منجرة'

    order_id = fields.Many2one('carpentry.order', required=True, ondelete='cascade')
    product_type = fields.Selection(CATEGORIES, 'النوع', default='bedroom')
    name = fields.Char('الوصف', required=True)
    width = fields.Float('العرض (سم)')
    height = fields.Float('الارتفاع (سم)')
    thickness = fields.Float('السماكة (سم)')
    wood_type = fields.Char('الخامة / نوع الخشب')
    color = fields.Char('اللون')
    qty = fields.Float('الكمية', default=1.0)
    unit_price = fields.Float('سعر الوحدة')
    subtotal = fields.Float('المجموع', compute='_compute_subtotal', store=True)

    @api.depends('qty', 'unit_price')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.qty * line.unit_price


class CarpentryPayment(models.Model):
    _name = 'carpentry.payment'
    _description = 'دفعة'
    _order = 'date desc, id desc'

    order_id = fields.Many2one('carpentry.order', required=True, ondelete='cascade')
    date = fields.Date('التاريخ', default=fields.Date.context_today, required=True)
    amount = fields.Float('المبلغ', required=True)
    method = fields.Selection([
        ('cash', 'نقداً'),
        ('transfer', 'حوالة'),
        ('other', 'أخرى'),
    ], 'الطريقة', default='cash')
    note = fields.Char('ملاحظة')

    @api.constrains('amount', 'order_id')
    def _check_amount(self):
        for payment in self:
            if payment.amount <= 0:
                raise ValidationError('مبلغ الدفعة يجب أن يكون أكبر من صفر.')
            order = payment.order_id
            paid = sum(order.payment_ids.mapped('amount'))
            if paid > order.amount_total + 0.005:
                raise ValidationError(
                    'مجموع الدفعات (%s) يتجاوز إجمالي الطلب (%s).'
                    % (paid, order.amount_total))
