from odoo import api, fields, models


class StockScrap(models.Model):
    _inherit = "stock.scrap"

    mcc_production_id = fields.Many2one(
        "mrp.production", string="Related Manufacturing Order",
        help="Optional analytical link to the manufacturing order that caused this scrap.",
    )
    mcc_scrap_valuation = fields.Monetary(
        string="Scrap Stock Valuation", compute="_compute_mcc_scrap_valuation",
        currency_field="mcc_currency_id",
    )
    mcc_currency_id = fields.Many2one(
        "res.currency", related="company_id.currency_id", readonly=True,
    )

    @api.depends("move_ids.value")
    def _compute_mcc_scrap_valuation(self):
        # Odoo 19: stock.scrap has no ``move_id`` — its moves are ``move_ids``
        # (one2many), and each move carries its own valuation in ``value``
        # (the old ``stock.valuation.layer`` model no longer exists).
        for scrap in self:
            value = 0.0
            moves = scrap.move_ids
            if moves:
                value = abs(sum(moves.mapped("value")))
            scrap.mcc_scrap_valuation = value
