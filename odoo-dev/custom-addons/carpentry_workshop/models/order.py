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
    payment_ids = fields.One2many(
        'carpentry.order.payment', 'order_id', 'الدفعات')
    transfer_ids = fields.One2many(
        'carpentry.wallet.transfer', 'order_id', 'تحويلات المحفظة')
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
    # ----- الربط مع المبيعات والمخزون -----
    sale_order_id = fields.Many2one(
        'sale.order', 'أمر البيع', readonly=True, copy=False,
        help='أمر البيع (عرض السعر) الذي أُنشئ من هذا الطلب في تطبيق المبيعات.')
    delivery_picking_id = fields.Many2one(
        'stock.picking', 'تسليم المخزون', readonly=True, copy=False,
        help='حركة التسليم في المخزون التي أُنشئت عندما أصبح الطلب جاهزاً للتسليم.')

    @api.depends('line_ids.subtotal', 'payment_ids.amount',
                 'payment_ids.state', 'sale_order_id.amount_total')
    def _compute_amounts(self):
        """الإجمالي من أمر البيع إن وُجد (فهو مصدر الحقيقة بعد إرسال
        الطلب إلى المبيعات)، وإلا من بنود الطلب. المدفوع من الدفعات
        المرحّلة محاسبياً فقط (state = posted) — لا من سجل داخلي."""
        for order in self:
            total = order.sale_order_id.amount_total \
                if order.sale_order_id \
                else sum(order.line_ids.mapped('subtotal'))
            paid = sum(order.payment_ids.filtered(
                lambda p: p.state == 'posted').mapped('amount'))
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
        # المراحل النشطة فقط: المرحلة الملغاة لا تدخل في حساب مدة الإنتاج
        total = sum(max(d, 1) for d in
                    self.env['carpentry.stage'].search(
                        [('active', '=', True)]).mapped('duration_days'))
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

    # ----- أدوات الربط: مستودع المنجرة الواحد ومواقعه -----
    # كل حركات المنجرة موحّدة على مستودع واحد «مستودع المنجرة» (MNJ)
    # بثلاثة مواقع داخلية تحته: الخامات والإنتاج والمعرض. لا يُستخدم
    # المستودع الرئيسي WH في أي حركة منجرة.
    def _get_warehouse(self):
        """مستودع المنجرة: من الإعدادات أولاً، ثم سجل بيانات المنجرة،
        ثم مستودع الشركة (احتياطي فقط)."""
        self.ensure_one()
        raw = self.env['ir.config_parameter'].sudo().get_param(
            'carpentry_workshop.warehouse_id')
        wh = self.env['stock.warehouse']
        if raw:
            wh = wh.browse(int(raw)).exists()
        if not wh:
            wh = self.env.ref(
                'carpentry_workshop.carpentry_warehouse',
                raise_if_not_found=False) or wh
        if not wh:
            wh = self.env['stock.warehouse'].search(
                [('company_id', '=', self.company_id.id)], limit=1)
        return wh

    def _get_location(self, xml_id, name):
        """موقع من مواقع المنجرة الثلاثة: بالمعرّف الثابت أولاً،
        ثم بالبحث بالاسم تحت مخزون مستودع المنجرة."""
        loc = self.env.ref(
            'carpentry_workshop.%s' % xml_id, raise_if_not_found=False)
        if not loc:
            wh = self._get_warehouse()
            if wh:
                loc = self.env['stock.location'].search([
                    ('name', '=', name),
                    ('location_id', '=', wh.lot_stock_id.id),
                ], limit=1)
        return loc

    def _get_raw_location(self):
        """موقع «الخامات»: المواد الخام (ألواح، دهان، ...)."""
        self.ensure_one()
        return self._get_location('loc_carpentry_raw', 'الخامات')

    def _get_production_location(self):
        """موقع «الإنتاج»: ورشة التصنيع داخل مستودع المنجرة."""
        self.ensure_one()
        return self._get_location(
            'loc_carpentry_production', 'الإنتاج')

    def _get_showroom_location(self):
        """موقع «المعرض»: المنتجات الجاهزة للعرض والبيع."""
        self.ensure_one()
        return self._get_location('loc_carpentry_showroom', 'المعرض')

    def _get_production_virtual_location(self):
        """الموقع الافتراضي «الإنتاج» (usage=production) لشركة الطلب:
        منه تخرج المنتجات الجاهزة المصنّعة (نمط التصنيع في أودو).
        لا يوجد له معرّف ثابت في أودو 19، فيُبحث عنه بالاستخدام
        والشركة. استخدامه مصدراً للمنتج الجاهز يمنع ظهور رصيد
        سالب في موقع «الإنتاج» الحقيقي (المنتج يُصنَّع في الورشة
        فلا رصيد سابق له هناك)."""
        self.ensure_one()
        return self.env['stock.location'].search([
            ('usage', '=', 'production'),
            ('company_id', '=', self.company_id.id),
        ], limit=1)

    @api.model
    def _validate_picking(self, picking):
        """تأكيد حركة مخزنية برمجياً: تأكيد ثم حجز ثم تحديد الكميات
        المنفذة ثم تنفيذ. ضبط quantity وحده لا يكفي لأن الحركة لا تُنفذ
        إلا بعد وضع علامة picked على بنودها (سلوك Odoo 19)."""
        picking.action_confirm()
        picking.action_assign()
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
            move.picked = True
        picking._action_done()

    # ----- الربط مع المبيعات -----
    def _create_sale_order(self):
        """إنشاء أمر بيع (عرض سعر بحالة مسودة) من بنود الطلب، مرة واحدة
        فقط. كل بند يتحول إلى سطر بيع بمنتجه؛ والبند الذي بلا منتج
        يُنشأ له منتج مخزّن من وصفه وسعره."""
        SaleOrder = self.env['sale.order'].sudo()
        for order in self:
            if order.sale_order_id or not order.line_ids:
                continue
            addr = order.partner_id.address_get(['invoice', 'delivery'])
            lines = []
            for line in order.line_ids:
                product = line._ensure_product()
                lines.append((0, 0, {
                    'product_id': product.id,
                    'name': line.name,
                    'product_uom_qty': line.qty,
                    'product_uom_id': product.uom_id.id,
                    'price_unit': line.unit_price,
                }))
            if not lines:
                continue
            wh = order._get_warehouse()
            so = SaleOrder.create({
                'partner_id': order.partner_id.id,
                'company_id': order.company_id.id,
                'warehouse_id': wh.id if wh else False,
                'user_id': order.env.user.id,
                'origin': order.name,
                'partner_invoice_id': addr['invoice'],
                'partner_shipping_id': addr['delivery'],
                'order_line': lines,
            })
            order.sale_order_id = so.id
        return self.sale_order_id

    def action_create_sale_order(self):
        """زر يدوي: إنشاء أمر البيع وفتحه (للحجوزات القديمة أو لمن يريد
        إرسال الطلب إلى المبيعات قبل التأكيد)."""
        self._create_sale_order()
        if not self.sale_order_id:
            raise UserError('لا توجد بنود في الطلب لإنشاء أمر بيع منها.')
        return self.action_view_sale_order()

    def action_view_sale_order(self):
        self.ensure_one()
        if not self.sale_order_id:
            raise UserError('لم يُنشأ أمر بيع لهذا الطلب بعد.')
        return {
            'type': 'ir.actions.act_window',
            'name': 'أمر البيع',
            'res_model': 'sale.order',
            'res_id': self.sale_order_id.id,
            'view_mode': 'form',
        }

    def action_view_delivery_picking(self):
        self.ensure_one()
        if not self.delivery_picking_id:
            raise UserError('لم تُنشأ حركة تسليم لهذا الطلب بعد.')
        return {
            'type': 'ir.actions.act_window',
            'name': 'تسليم المخزون',
            'res_model': 'stock.picking',
            'res_id': self.delivery_picking_id.id,
            'view_mode': 'form',
        }

    # ----- الربط مع المخزون: تسليم المنتجات الجاهزة من المعرض -----
    def _confirm_picking(self, picking):
        """تأكيد حركة مخزنية وحجز كمياتها فقط (دون تنفيذ): تُستخدم
        عند إنشاء حركة التسليم في مرحلة الجاهزية، فيبقى المنتج
        في المعرض محجوزاً حتى التسليم الفعلي."""
        picking.action_confirm()
        picking.action_assign()

    def _create_delivery_picking(self):
        """إنشاء حركة تسليم (صادر) للمنتجات الجاهزة من موقع «المعرض»
        إلى العميل، مرة واحدة فقط — دون تنفيذها: تُنفَّذ عند التسليم
        الفعلي (action_deliver) فيُفرَّغ المعرض حينها.
        إن كان لأمر البيع تسليم صادر مفتوح (أُنشئ عند تأكيد أمر البيع)
        يُعاد توجيه مصدره إلى المعرض ويُحجَز هو بدل إنشاء واحد جديد،
        حتى لا يُخصم المخزون مرتين. وإن كان التسليم منفذاً أصلاً
        نربط به فقط."""
        Picking = self.env['stock.picking'].sudo()
        customers_loc = self.env.ref('stock.stock_location_customers')
        for order in self:
            if order.delivery_picking_id:
                continue
            wh = order._get_warehouse()
            show_loc = order._get_showroom_location()
            if not wh or not show_loc:
                continue
            if order.sale_order_id:
                done_pick = order.sale_order_id.picking_ids.filtered(
                    lambda p: p.picking_type_id.code == 'outgoing'
                    and p.state == 'done')
                if done_pick:
                    order.delivery_picking_id = done_pick[:1].id
                    continue
                open_pick = order.sale_order_id.picking_ids.filtered(
                    lambda p: p.picking_type_id.code == 'outgoing'
                    and p.state not in ('done', 'cancel'))
                if open_pick:
                    pick = open_pick[:1]
                    # التسليم من المعرض لا من مخزون المستودع الرئيسي
                    pick.write({'location_id': show_loc.id})
                    for mv in pick.move_ids:
                        mv.write({'location_id': show_loc.id})
                    self._confirm_picking(pick)
                    order.delivery_picking_id = pick.id
                    continue
            so_lines = order.sale_order_id.order_line if order.sale_order_id else self.env['sale.order.line']
            moves = []
            for line in order.line_ids:
                product = line.product_id
                if not product or not product.is_storable or not line.qty:
                    continue
                so_line = so_lines.filtered(
                    lambda l: l.product_id == product)[:1]
                moves.append((0, 0, {
                    'product_id': product.id,
                    'product_uom_qty': line.qty,
                    'product_uom': product.uom_id.id,
                    'location_id': show_loc.id,
                    'location_dest_id': customers_loc.id,
                    'picking_type_id': wh.out_type_id.id,
                    'company_id': order.company_id.id,
                    'sale_line_id': so_line.id if so_line else False,
                    'origin': order.sale_order_id.name
                    if order.sale_order_id else order.name,
                }))
            if not moves:
                continue
            picking = Picking.create({
                'picking_type_id': wh.out_type_id.id,
                'location_id': show_loc.id,
                'location_dest_id': customers_loc.id,
                'partner_id': order.partner_id.id,
                'origin': order.sale_order_id.name
                if order.sale_order_id else order.name,
                'company_id': order.company_id.id,
                'move_ids': moves,
            })
            # تأكيد وحجز فقط؛ التنفيذ عند التسليم الفعلي
            self._confirm_picking(picking)
            order.delivery_picking_id = picking.id
        return self.delivery_picking_id

    def _move_finished_to_showroom(self):
        """نقل المنتجات الجاهزة من موقع الإنتاج الافتراضي إلى
        «المعرض» عند جاهزية الطلب (حركة داخلية في مستودع المنجرة)،
        حتى تكون في المعرض قبل التسليم. المنتج الجاهز يُصنَّع في
        الورشة فلا رصيد سابق له في موقع «الإنتاج» الحقيقي؛ لذلك
        مصدر الحركة هو الموقع الافتراضي «الإنتاج» (usage=production،
        نمط التصنيع في أودو) وليس الموقع الحقيقي، حتى لا يظهر
        رصيد سالب في «الإنتاج». الخامات المستهلكة تبقى في موقع
        «الإنتاج» الحقيقي (نُقلت إليه عند بدء الإنتاج)."""
        Picking = self.env['stock.picking'].sudo()
        for order in self:
            wh = order._get_warehouse()
            prod_loc = order._get_production_virtual_location()
            show_loc = order._get_showroom_location()
            if not wh or not prod_loc or not show_loc:
                continue
            moves = []
            for line in order.line_ids:
                product = line.product_id
                if not product or not product.is_storable or not line.qty:
                    continue
                moves.append((0, 0, {
                    'product_id': product.id,
                    'product_uom_qty': line.qty,
                    'product_uom': product.uom_id.id,
                    'location_id': prod_loc.id,
                    'location_dest_id': show_loc.id,
                    'picking_type_id': wh.int_type_id.id,
                    'company_id': order.company_id.id,
                    'origin': order.name,
                }))
            if not moves:
                continue
            picking = Picking.create({
                'picking_type_id': wh.int_type_id.id,
                'location_id': prod_loc.id,
                'location_dest_id': show_loc.id,
                'origin': order.name,
                'company_id': order.company_id.id,
                'move_ids': moves,
            })
            self._validate_picking(picking)

    def _return_finished_from_showroom(self):
        """إرجاع المنتجات الجاهزة من «المعرض» إلى موقع الإنتاج
        الافتراضي عند إلغاء طلب جاهز (عكس نقل الجاهزية)، حتى لا
        يبقى منتج جاهز في المعرض لطلب ملغي."""
        Picking = self.env['stock.picking'].sudo()
        for order in self:
            wh = order._get_warehouse()
            prod_loc = order._get_production_virtual_location()
            show_loc = order._get_showroom_location()
            if not wh or not prod_loc or not show_loc:
                continue
            moves = []
            for line in order.line_ids:
                product = line.product_id
                if not product or not product.is_storable or not line.qty:
                    continue
                moves.append((0, 0, {
                    'product_id': product.id,
                    'product_uom_qty': line.qty,
                    'product_uom': product.uom_id.id,
                    'location_id': show_loc.id,
                    'location_dest_id': prod_loc.id,
                    'picking_type_id': wh.int_type_id.id,
                    'company_id': order.company_id.id,
                    'origin': order.name,
                }))
            if not moves:
                continue
            picking = Picking.create({
                'picking_type_id': wh.int_type_id.id,
                'location_id': show_loc.id,
                'location_dest_id': prod_loc.id,
                'origin': order.name,
                'company_id': order.company_id.id,
                'move_ids': moves,
            })
            self._validate_picking(picking)

    # ----- الربط مع المخزون: استهلاك الخامات وإرجاعها -----
    def _create_material_stock_moves(self, direction):
        """حركات مخزنية حقيقية للخامات المرتبطة بمنتج مخزون، كلها
        داخل مستودع المنجرة:
        'out' = استهلاك (الخامات -> الإنتاج) عند بدء الإنتاج،
        'in'  = إرجاع (الإنتاج -> الخامات) عند إلغاء الطلب.
        الخامة بلا منتج مرتبط تكتفي بالحركة الداخلية للمنجرة."""
        Picking = self.env['stock.picking'].sudo()
        for order in self:
            wh = order._get_warehouse()
            raw_loc = order._get_raw_location()
            prod_loc = order._get_production_location()
            if not wh or not raw_loc or not prod_loc:
                continue
            if direction == 'out':
                src, dst = raw_loc, prod_loc
            else:
                src, dst = prod_loc, raw_loc
            moves = []
            for line in order.material_ids:
                product = line.material_id.product_id
                if not product or not product.is_storable or not line.qty:
                    continue
                moves.append((0, 0, {
                    'product_id': product.id,
                    'product_uom_qty': line.qty,
                    'product_uom': product.uom_id.id,
                    'location_id': src.id,
                    'location_dest_id': dst.id,
                    'picking_type_id': wh.int_type_id.id,
                    'company_id': order.company_id.id,
                    'origin': order.name,
                }))
            if not moves:
                continue
            picking = Picking.create({
                'picking_type_id': wh.int_type_id.id,
                'location_id': src.id,
                'location_dest_id': dst.id,
                'origin': order.name,
                'company_id': order.company_id.id,
                'move_ids': moves,
            })
            self._validate_picking(picking)

    # ----- الأزرار -----
    def action_book(self):
        for order in self:
            if not order.delivery_date:
                raise UserError('حدّد تاريخ التسليم قبل الحجز.')
        self.write({'state': 'booked'})
        # الحجز يظهر في المبيعات كعرض سعر
        self._create_sale_order()

    def action_confirm(self):
        for order in self:
            if not order.delivery_date:
                raise UserError('حدّد تاريخ التسليم قبل التأكيد.')
            if not order.line_ids:
                raise UserError('أضف بنداً واحداً على الأقل.')
        self.write({'state': 'confirmed'})
        # تأكيد الطلب ينشئ أمر البيع إن لم يكن موجوداً
        self._create_sale_order()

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
        # المنتج الجاهز إلى المعرض أولاً، ثم حركة التسليم منه للعميل
        self._move_finished_to_showroom()
        self._create_delivery_picking()
        self.write({'state': 'ready'})

    def action_deliver(self):
        for order in self:
            if order.state != 'ready':
                raise UserError('لا يمكن تسليم الطلب إلا بعد أن يصبح جاهزاً للتسليم.')
        # تنفيذ حركة التسليم من المعرض إلى العميل (فيُفرَّغ المعرض)
        for order in self:
            pick = order.delivery_picking_id
            if pick and pick.state not in ('done', 'cancel'):
                self._validate_picking(pick)
        self.write({'state': 'delivered'})

    def action_cancel(self):
        for order in self:
            if order.state in ('delivered', 'cancel'):
                raise UserError('لا يمكن إلغاء طلب تم تسليمه أو ملغي أصلاً.')
        self._return_materials()
        # إلغاء حركة التسليم المحجوزة (إن وُجدت ولم تُنفَّذ) لتحرير الحجز
        for order in self:
            pick = order.delivery_picking_id
            if pick and pick.state not in ('done', 'cancel'):
                pick.action_cancel()
        # إرجاع المنتج الجاهز من المعرض إن كان الطلب جاهزاً (عكس
        # نقل الجاهزية)، حتى لا يبقى منتج جاهز في المعرض لطلب ملغي
        for order in self:
            if order.state == 'ready':
                order._return_finished_from_showroom()
        # إلغاء عرض السعر المرتبط إن كان ما زال مسودة ولم يُؤكد بيعاً
        for order in self:
            so = order.sale_order_id
            if so and so.state in ('draft', 'sent'):
                so.sudo().action_cancel()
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
        # خصم فعلي من مخزون أودو للخامات المرتبطة بمنتج مخزون
        self._create_material_stock_moves('out')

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
        # إرجاع فعلي إلى مخزون أودو للخامات المرتبطة بمنتج مخزون
        self._create_material_stock_moves('in')

    def action_generate_plan(self):
        """توليد مهام الإنتاج بالتتابع، مع تخطي العطل الأسبوعية والإجازات."""
        Task = self.env['carpentry.task']
        cal = self.env['carpentry.calendar']
        rules = cal.get_rules()
        # المراحل النشطة فقط: المرحلة الملغاة لا تولّد مهمة
        stages = self.env['carpentry.stage'].search([('active', '=', True)])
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
    product_id = fields.Many2one(
        'product.product', 'المنتج', domain=[('sale_ok', '=', True)],
        help='منتج أودو المرتبط بالبند؛ يظهر به في المبيعات والمخزون. '
             'إن تركته فارغاً يُنشأ منتج مخزّن تلقائياً من الوصف والسعر '
             'عند إرسال الطلب إلى المبيعات.')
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

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            if not self.name:
                self.name = self.product_id.display_name
            if not self.unit_price:
                self.unit_price = self.product_id.list_price

    def _ensure_product(self):
        """إرجاع منتج البند، وإنشاء منتج مخزّن من الوصف والسعر إن لم
        يكن مرتبطاً بمنتج بعد."""
        self.ensure_one()
        if self.product_id:
            return self.product_id
        product = self.env['product.product'].sudo().create({
            'name': self.name or 'منتج منجرة',
            'type': 'consu',
            'is_storable': True,
            'list_price': self.unit_price or 0.0,
            'sale_ok': True,
            'purchase_ok': False,
        })
        self.product_id = product.id
        return product
