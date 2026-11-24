from odoo import fields, models

class HrEmployee(models.Model):
    _inherit = "hr.employee"

    mhr_monthly_wage = fields.Monetary(string="الراتب الشهري", currency_field="mhr_currency_id", tracking=True)
    mhr_monthly_allowance = fields.Monetary(string="البدلات الشهرية", currency_field="mhr_currency_id", tracking=True)
    mhr_currency_id = fields.Many2one(related="company_id.currency_id", readonly=True)
    mhr_loan_ids = fields.One2many("mhr.loan", "employee_id", string="السلف")
    mhr_payslip_ids = fields.One2many("mhr.payslip", "employee_id", string="كشوف الرواتب")
