from odoo import api, fields, models


class MrpWorkorder(models.Model):
    _inherit = "mrp.workorder"

    mcc_standard_duration_hours = fields.Float(
        string="Standard Duration (Hours)", compute="_compute_mcc_costs", store=True,
        digits=(16, 4),
    )
    mcc_actual_duration_hours = fields.Float(
        string="Actual Duration (Hours)", compute="_compute_mcc_costs", store=True,
        digits=(16, 4),
    )
    mcc_hourly_rate = fields.Monetary(
        string="Work Center Hourly Rate", compute="_compute_mcc_costs", store=True,
        currency_field="mcc_currency_id",
    )
    mcc_standard_labor_cost = fields.Monetary(
        string="Standard Labor Cost", compute="_compute_mcc_costs", store=True,
        currency_field="mcc_currency_id",
    )
    mcc_actual_labor_cost = fields.Monetary(
        string="Actual Labor Cost", compute="_compute_mcc_costs", store=True,
        currency_field="mcc_currency_id",
    )
    mcc_time_variance_hours = fields.Float(
        string="Time Variance (Hours)", compute="_compute_mcc_costs", store=True,
        digits=(16, 4),
    )
    mcc_labor_variance = fields.Monetary(
        string="Labor Cost Variance", compute="_compute_mcc_costs", store=True,
        currency_field="mcc_currency_id",
    )
    mcc_currency_id = fields.Many2one(
        "res.currency", related="company_id.currency_id", readonly=True,
    )

    @api.depends("duration", "duration_expected", "workcenter_id", "workcenter_id.costs_hour",
                 "company_id")
    def _compute_mcc_costs(self):
        for wo in self:
            # Odoo work-order duration fields are expressed in minutes.
            actual_minutes = float(getattr(wo, "duration", 0.0) or 0.0)
            standard_minutes = float(getattr(wo, "duration_expected", 0.0) or 0.0)
            rate = float(getattr(wo.workcenter_id, "costs_hour", 0.0) or 0.0)
            actual_hours = actual_minutes / 60.0
            standard_hours = standard_minutes / 60.0
            wo.mcc_actual_duration_hours = actual_hours
            wo.mcc_standard_duration_hours = standard_hours
            wo.mcc_hourly_rate = rate
            wo.mcc_actual_labor_cost = actual_hours * rate
            wo.mcc_standard_labor_cost = standard_hours * rate
            wo.mcc_time_variance_hours = actual_hours - standard_hours
            wo.mcc_labor_variance = wo.mcc_actual_labor_cost - wo.mcc_standard_labor_cost
