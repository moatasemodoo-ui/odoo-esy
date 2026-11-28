from odoo import api, fields, models


class MrpProduction(models.Model):
    _inherit = "mrp.production"

    mcc_standard_labor_cost = fields.Monetary(
        string="Standard Labor Cost", compute="_compute_mcc_cost_summary",
        currency_field="mcc_currency_id",
    )
    mcc_actual_labor_cost = fields.Monetary(
        string="Actual Labor Cost", compute="_compute_mcc_cost_summary",
        currency_field="mcc_currency_id",
    )
    mcc_labor_variance = fields.Monetary(
        string="Labor Cost Variance", compute="_compute_mcc_cost_summary",
        currency_field="mcc_currency_id",
    )
    mcc_planned_material_cost = fields.Monetary(
        string="Estimated Material Cost", compute="_compute_mcc_cost_summary",
        currency_field="mcc_currency_id",
    )
    mcc_actual_material_cost = fields.Monetary(
        string="Actual Material Valuation", compute="_compute_mcc_cost_summary",
        currency_field="mcc_currency_id",
    )
    mcc_actual_total_cost = fields.Monetary(
        string="Analytical Actual Manufacturing Cost", compute="_compute_mcc_cost_summary",
        currency_field="mcc_currency_id",
    )
    mcc_actual_unit_cost = fields.Monetary(
        string="Analytical Actual Unit Cost", compute="_compute_mcc_cost_summary",
        currency_field="mcc_currency_id",
    )
    mcc_cost_variance = fields.Monetary(
        string="Actual vs Estimated Cost", compute="_compute_mcc_cost_summary",
        currency_field="mcc_currency_id",
    )
    mcc_output_valuation = fields.Monetary(
        string="Finished Goods Stock Valuation", compute="_compute_mcc_cost_summary",
        currency_field="mcc_currency_id",
    )
    mcc_currency_id = fields.Many2one(
        "res.currency", related="company_id.currency_id", readonly=True,
    )

    def _mcc_move_valuation(self, moves):
        """Read the valuation stored on the stock moves themselves.

        Odoo 19 removed the ``stock.valuation.layer`` model: each stock move
        now carries its own valuation in ``stock.move.value`` (set when the
        move is done, via ``_get_value()``). Summing the moves' own values
        is the Odoo 19 equivalent of summing their valuation layers.
        This only reads values; it never creates or modifies them.
        """
        if not moves:
            return 0.0
        return sum(moves.mapped("value"))

    @api.depends(
        "workorder_ids.duration", "workorder_ids.duration_expected",
        "workorder_ids.workcenter_id.costs_hour",
        "move_raw_ids.product_uom_qty", "move_raw_ids.product_id.standard_price",
        "move_raw_ids.state", "move_raw_ids.value",
        "move_finished_ids.state", "move_finished_ids.value", "qty_produced",
    )
    def _compute_mcc_cost_summary(self):
        for mo in self:
            workorders = mo.workorder_ids
            standard_labor = sum(workorders.mapped("mcc_standard_labor_cost"))
            actual_labor = sum(workorders.mapped("mcc_actual_labor_cost"))

            # This is an estimate only: current product standard cost is not a historical
            # planned-cost snapshot. Actual consumption is taken from stock valuation layers.
            estimated_material = 0.0
            for move in mo.move_raw_ids:
                if move.state != "cancel":
                    qty = float(getattr(move, "product_uom_qty", 0.0) or 0.0)
                    estimated_material += qty * float(move.product_id.standard_price or 0.0)

            actual_material = abs(self._mcc_move_valuation(mo.move_raw_ids))
            output_value = self._mcc_move_valuation(mo.move_finished_ids)
            total = actual_material + actual_labor
            produced = float(getattr(mo, "qty_produced", 0.0) or 0.0)
            if not produced:
                produced = float(getattr(mo, "product_qty", 0.0) or 0.0)

            mo.mcc_standard_labor_cost = standard_labor
            mo.mcc_actual_labor_cost = actual_labor
            mo.mcc_labor_variance = actual_labor - standard_labor
            mo.mcc_planned_material_cost = estimated_material
            mo.mcc_actual_material_cost = actual_material
            mo.mcc_actual_total_cost = total
            mo.mcc_actual_unit_cost = total / produced if produced else 0.0
            mo.mcc_cost_variance = (actual_material + actual_labor) - (
                estimated_material + standard_labor
            )
            mo.mcc_output_valuation = output_value
