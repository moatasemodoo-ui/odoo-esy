from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class MhrPayrollBatch(models.Model):
    _name = "mhr.payroll.batch"
    _description = "Payroll Batch"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_from desc, id desc"

    name = fields.Char(required=True, copy=False, default="جديد", tracking=True)
    date_from = fields.Date(required=True, default=lambda self: fields.Date.start_of(fields.Date.today(), "month"))
    date_to = fields.Date(required=True, default=lambda self: fields.Date.end_of(fields.Date.today(), "month"))
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    employee_ids = fields.Many2many("hr.employee", string="الموظفون", domain="[(\'company_id\', \'=\', company_id)]")
    payslip_ids = fields.One2many("mhr.payslip", "batch_id", string="كشوف الرواتب")
    state = fields.Selection([("draft", "مسودة"), ("generated", "تم الإنشاء"), ("confirmed", "معتمد"), ("done", "مكتمل")], default="draft", tracking=True)
    total_net = fields.Monetary(compute="_compute_total", currency_field="currency_id")
    currency_id = fields.Many2one(related="company_id.currency_id")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "جديد") == "جديد":
                vals["name"] = self.env["ir.sequence"].next_by_code("mhr.payroll.batch") or "مسير رواتب"
        return super().create(vals_list)

    @api.depends("payslip_ids.net_amount")
    def _compute_total(self):
        for rec in self:
            rec.total_net = sum(rec.payslip_ids.mapped("net_amount"))

    def action_generate(self):
        for batch in self:
            if batch.payslip_ids:
                raise UserError(_("يوجد كشوف منشأة لهذا المسير بالفعل."))
            employees = batch.employee_ids or self.env["hr.employee"].search([("company_id", "=", batch.company_id.id), ("active", "=", True)])
            if not employees:
                raise UserError(_("لا يوجد موظفون لإنشاء المسير."))
            for employee in employees:
                self.env["mhr.payslip"].create({"batch_id": batch.id, "employee_id": employee.id, "date_from": batch.date_from, "date_to": batch.date_to})
            batch.state = "generated"

    def action_confirm(self):
        for batch in self:
            if not batch.payslip_ids:
                raise UserError(_("أنشئ كشوف الرواتب أولاً."))
            for slip in batch.payslip_ids.filtered(lambda s: s.state == "draft"):
                slip.action_confirm()
            batch.state = "confirmed"

class MhrPayslip(models.Model):
    _name = "mhr.payslip"
    _description = "Employee Payslip"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_to desc, id desc"

    name = fields.Char(required=True, copy=False, default="جديد", tracking=True)
    batch_id = fields.Many2one("mhr.payroll.batch", ondelete="restrict")
    employee_id = fields.Many2one("hr.employee", required=True, tracking=True)
    company_id = fields.Many2one(related="employee_id.company_id", store=True)
    currency_id = fields.Many2one(related="company_id.currency_id")
    date_from = fields.Date(required=True)
    date_to = fields.Date(required=True)
    wage = fields.Monetary(string="الراتب الأساسي", currency_field="currency_id")
    allowance = fields.Monetary(string="البدلات", currency_field="currency_id")
    reward_amount = fields.Monetary(compute="_compute_amounts", store=True, currency_field="currency_id")
    penalty_amount = fields.Monetary(compute="_compute_amounts", store=True, currency_field="currency_id")
    absence_amount = fields.Monetary(compute="_compute_amounts", store=True, currency_field="currency_id")
    loan_amount = fields.Monetary(compute="_compute_amounts", store=True, currency_field="currency_id")
    gross_amount = fields.Monetary(compute="_compute_amounts", store=True, currency_field="currency_id")
    net_amount = fields.Monetary(compute="_compute_amounts", store=True, currency_field="currency_id")
    adjustment_ids = fields.One2many("mhr.adjustment", "payslip_id", string="المكافآت والجزاءات")
    installment_ids = fields.One2many("mhr.loan.installment", "payslip_id", string="أقساط السلف")
    state = fields.Selection([("draft", "مسودة"), ("confirmed", "معتمد"), ("paid", "تم التسليم"), ("cancel", "ملغى")], default="draft", tracking=True)
    accrual_move_id = fields.Many2one("account.move", string="قيد استحقاق الراتب", readonly=True, copy=False)
    payment_move_id = fields.Many2one("account.move", string="قيد تسليم الراتب", readonly=True, copy=False)
    paid_date = fields.Date(readonly=True, tracking=True)
    paid_by = fields.Many2one("res.users", readonly=True, tracking=True)
    receipt_reference = fields.Char(string="مرجع التسليم", tracking=True)
    notes = fields.Text()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "جديد") == "جديد":
                vals["name"] = self.env["ir.sequence"].next_by_code("mhr.payslip") or "كشف راتب"
        records = super().create(vals_list)
        for rec in records:
            rec._prepare_inputs()
        return records

    def _prepare_inputs(self):
        for rec in self:
            rec.wage = rec.employee_id.mhr_monthly_wage
            rec.allowance = rec.employee_id.mhr_monthly_allowance
            # Attach approved adjustments for the period; do not overwrite records already assigned elsewhere.
            adjustments = self.env["mhr.adjustment"].search([("employee_id", "=", rec.employee_id.id), ("state", "=", "approved"), ("date", ">=", rec.date_from), ("date", "<=", rec.date_to), ("payslip_id", "=", False)])
            adjustments.write({"payslip_id": rec.id})
            installments = self.env["mhr.loan.installment"].search([("employee_id", "=", rec.employee_id.id), ("state", "=", "pending"), ("due_date", "<=", rec.date_to), ("loan_id.state", "=", "disbursed"), ("payslip_id", "=", False)])
            installments.write({"payslip_id": rec.id})

    @api.depends("wage", "allowance", "adjustment_ids.amount", "adjustment_ids.days", "adjustment_ids.deduction_amount", "adjustment_ids.kind", "installment_ids.amount", "adjustment_ids.state", "installment_ids.state")
    def _compute_amounts(self):
        for rec in self:
            rewards = sum(rec.adjustment_ids.filtered(lambda a: a.kind == "reward").mapped("amount"))
            penalties = sum(rec.adjustment_ids.filtered(lambda a: a.kind == "penalty").mapped("amount")) + sum(rec.adjustment_ids.filtered(lambda a: a.kind in ("absence", "late")).mapped("deduction_amount"))
            # Absence and lateness quantities are displayed for review; the administrator enters their monetary deduction as a penalty adjustment.
            absence = sum(rec.adjustment_ids.filtered(lambda a: a.kind in ("absence", "late")).mapped("days"))
            loans = sum(rec.installment_ids.filtered(lambda i: i.state == "pending").mapped("amount"))
            gross = rec.wage + rec.allowance + rewards
            rec.reward_amount = rewards
            rec.penalty_amount = penalties
            rec.absence_amount = absence
            rec.loan_amount = loans
            rec.gross_amount = gross
            rec.net_amount = max(gross - penalties - loans, 0.0)

    def action_confirm(self):
        for rec in self:
            if rec.state != "draft":
                continue
            company = rec.company_id
            required = [company.mhr_salary_expense_account_id, company.mhr_salary_payable_account_id, company.mhr_loan_account_id, company.mhr_payroll_journal_id]
            if not all(required):
                raise UserError(_("أكمل إعداد حساب مصروف الرواتب، الرواتب المستحقة، السلف، ودفتر اليومية في إعدادات الشركة."))
            if rec.penalty_amount and not company.mhr_penalty_account_id:
                raise UserError(_("حدد حساب الجزاءات في إعدادات Mohammed HR قبل اعتماد هذا الكشف."))
            journal = company.mhr_payroll_journal_id
            lines = []
            base_and_allowance = rec.wage + rec.allowance
            if base_and_allowance:
                lines.append((0, 0, {"name": rec.name + " - رواتب وبدلات", "account_id": company.mhr_salary_expense_account_id.id, "debit": base_and_allowance, "credit": 0}))
            if rec.reward_amount:
                reward_account = company.mhr_reward_account_id or company.mhr_salary_expense_account_id
                lines.append((0, 0, {"name": rec.name + " - مكافآت", "account_id": reward_account.id, "debit": rec.reward_amount, "credit": 0}))
            if rec.penalty_amount:
                lines.append((0, 0, {"name": rec.name + " - جزاءات", "account_id": company.mhr_penalty_account_id.id, "debit": 0, "credit": rec.penalty_amount}))
            if rec.loan_amount:
                lines.append((0, 0, {"name": rec.name + " - أقساط سلف", "account_id": company.mhr_loan_account_id.id, "debit": 0, "credit": rec.loan_amount}))
            if rec.net_amount:
                lines.append((0, 0, {"name": rec.name + " - صافي مستحق", "account_id": company.mhr_salary_payable_account_id.id, "debit": 0, "credit": rec.net_amount}))
            move = self.env["account.move"].create({"move_type": "entry", "date": rec.date_to, "journal_id": journal.id, "ref": rec.name, "line_ids": lines})
            move.action_post()
            rec.accrual_move_id = move.id
            rec.adjustment_ids.filtered(lambda a: a.state == "approved").write({"state": "applied"})
            rec.installment_ids.filtered(lambda i: i.state == "pending").write({"state": "deducted"})
            rec.state = "confirmed"

    def action_mark_paid(self):
        for rec in self:
            if rec.state != "confirmed":
                raise UserError(_("يجب اعتماد كشف الراتب قبل تسجيل التسليم."))
            company = rec.company_id
            journal = company.mhr_payroll_journal_id
            bank_account = journal.default_account_id if journal else False
            if not bank_account:
                raise UserError(_("حدد الحساب الافتراضي لدفتر اليومية المستخدم في تسليم الرواتب."))
            if rec.net_amount:
                move = self.env["account.move"].create({"move_type": "entry", "date": fields.Date.context_today(rec), "journal_id": journal.id, "ref": _("تسليم راتب: %s") % rec.name, "line_ids": [(0, 0, {"name": rec.name, "account_id": company.mhr_salary_payable_account_id.id, "debit": rec.net_amount, "credit": 0}), (0, 0, {"name": rec.name, "account_id": bank_account.id, "debit": 0, "credit": rec.net_amount})]})
                move.action_post()
                rec.payment_move_id = move.id
            rec.write({"state": "paid", "paid_date": fields.Date.context_today(rec), "paid_by": self.env.user.id})
            rec.message_post(body=_("تم تسجيل تسليم الراتب بواسطة %s بتاريخ %s") % (self.env.user.name, rec.paid_date))

    def action_cancel(self):
        for rec in self:
            if rec.accrual_move_id or rec.payment_move_id:
                raise UserError(_("لا يمكن إلغاء كشف مرتبط بقيود محاسبية؛ اعكس القيود أولاً."))
            rec.adjustment_ids.write({"state": "approved", "payslip_id": False})
            rec.installment_ids.write({"state": "pending", "payslip_id": False})
            rec.state = "cancel"
