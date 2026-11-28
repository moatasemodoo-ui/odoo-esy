from odoo import fields, models


class MrpUnbuild(models.Model):
    _inherit = "mrp.unbuild"

    mcc_original_labor_cost = fields.Monetary(
        string="Original Consumed Labor Cost", compute="_compute_mcc_unbuild_cost",
        currency_field="mcc_currency_id",
    )
    mcc_returned_material_value = fields.Monetary(
        string="Returned Material Valuation", compute="_compute_mcc_unbuild_cost",
        currency_field="mcc_currency_id",
    )
    mcc_currency_id = fields.Many2one(
        "res.currency", related="company_id.currency_id", readonly=True,
    )

    def _compute_mcc_unbuild_cost(self):
        for unbuild in self:
            mo = False
            for field_name in ("mo_id", "production_id"):
                if field_name in unbuild._fields and unbuild[field_name]:
                    mo = unbuild[field_name]
                    break
            unbuild.mcc_original_labor_cost = (
                sum(mo.workorder_ids.mapped("mcc_actual_labor_cost")) if mo else 0.0
            )
            # Returned material value is intentionally not guessed. Odoo's resulting
            # stock valuation layers remain the authoritative source for the return.
            unbuild.mcc_returned_material_value = 0.0
