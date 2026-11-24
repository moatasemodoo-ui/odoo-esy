import re

from odoo import Command, api, fields, models, _
from odoo.exceptions import ValidationError


def normalize_phone(value):
    """Normalize a phone number to a stable international-looking key."""
    digits = re.sub(r"\D", "", value or "")
    if digits.startswith("00"):
        digits = digits[2:]
    if not digits:
        return False
    return f"+{digits}"


class FlousflowWhatsappNumber(models.Model):
    _name = "flousflow.whatsapp.number"
    _description = "Flous Flow WhatsApp Number"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "company_id, name, id"
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    phone_number = fields.Char(required=True, tracking=True)
    phone_normalized = fields.Char(
        required=True,
        index=True,
        readonly=True,
        copy=False,
    )
    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
        ondelete="cascade",
    )
    primary_team_id = fields.Many2one(
        "flousflow.whatsapp.team",
        required=True,
        check_company=True,
        tracking=True,
    )
    allowed_team_ids = fields.Many2many(
        "flousflow.whatsapp.team",
        "flousflow_whatsapp_number_team_rel",
        "number_id",
        "team_id",
        string="Additional Allowed Teams",
        check_company=True,
    )
    manager_user_id = fields.Many2one(
        "res.users",
        string="Number Manager",
        check_company=True,
        domain="[('share', '=', False)]",
    )
    member_line_ids = fields.One2many(
        "flousflow.whatsapp.number.member",
        "number_id",
        string="Direct User Rules",
    )
    allowed_user_ids = fields.Many2many(
        "res.users",
        "flousflow_whatsapp_number_allow_rel",
        "number_id",
        "user_id",
        readonly=True,
        copy=False,
    )
    denied_user_ids = fields.Many2many(
        "res.users",
        "flousflow_whatsapp_number_deny_rel",
        "number_id",
        "user_id",
        readonly=True,
        copy=False,
    )
    connector_session_key = fields.Char(
        copy=False,
        index=True,
        groups="flousflow_whatsapp.group_whatsapp_admin",
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("qr", "Waiting for QR Scan"),
            ("connecting", "Connecting"),
            ("connected", "Connected"),
            ("reconnect", "Reconnect Required"),
            ("disabled", "Disabled"),
            ("error", "Error"),
        ],
        required=True,
        default="draft",
        tracking=True,
        index=True,
    )
    qr_image = fields.Binary(
        attachment=False,
        copy=False,
        groups="flousflow_whatsapp.group_whatsapp_admin",
    )
    last_connected_at = fields.Datetime(readonly=True, copy=False)
    last_error_summary = fields.Text(
        readonly=True,
        copy=False,
        groups="flousflow_whatsapp.group_whatsapp_admin",
    )
    allow_inbound = fields.Boolean(default=True)
    allow_outbound = fields.Boolean(default=True)
    assignment_mode = fields.Selection(
        [
            ("least_open_round_robin", "Least Open, then Round Robin"),
            ("manual", "Manual Claim"),
        ],
        required=True,
        default="least_open_round_robin",
    )
    first_response_minutes = fields.Integer(required=True, default=5)
    reply_response_minutes = fields.Integer(required=True, default=10)
    escalation_minutes = fields.Integer(required=True, default=15)
    attachment_limit_mb = fields.Integer(required=True, default=10)
    # Working hours for this number. When set it overrides the primary
    # team's calendar; when empty the primary team's calendar is used
    # (see effective_work_calendar_id). Routing reads the effective
    # calendar: outside working hours new conversations wait in the
    # queue instead of being assigned to an agent.
    work_calendar_id = fields.Many2one(
        "resource.calendar",
        string="Working Hours",
        check_company=True,
        domain="[('company_id', 'in', [company_id, False])]",
        help="Working hours for this number. Empty means the primary team's working hours are used. No calendar anywhere means routing is always active.",
    )
    effective_work_calendar_id = fields.Many2one(
        "resource.calendar",
        compute="_compute_effective_work_calendar",
        string="Effective Working Hours",
        readonly=True,
        help="The calendar routing actually uses: this number's own working hours, or the primary team's when the number has none.",
    )
    create_lead_automatically = fields.Boolean(default=False)
    last_assigned_user_id = fields.Many2one(
        "res.users",
        string="Last Assigned Agent",
        copy=False,
        readonly=True,
        check_company=True,
    )
    active = fields.Boolean(default=True)

    _phone_company_unique = models.Constraint(
        "UNIQUE(company_id, phone_normalized)",
        "This WhatsApp number already exists for the company.",
    )
    _session_company_unique = models.Constraint(
        "UNIQUE(company_id, connector_session_key)",
        "The connector session key must be unique per company.",
    )
    _positive_sla = models.Constraint(
        "CHECK(first_response_minutes > 0 AND reply_response_minutes > 0 "
        "AND escalation_minutes > 0)",
        "SLA durations must be greater than zero.",
    )
    _positive_attachment_limit = models.Constraint(
        "CHECK(attachment_limit_mb > 0)",
        "The attachment limit must be greater than zero.",
    )

    def _sync_direct_users(self):
        for number in self:
            active_lines = number.member_line_ids.filtered("active")
            allowed_ids = active_lines.filtered(
                lambda line: line.access_mode == "allow"
            ).user_id.ids
            denied_ids = active_lines.filtered(
                lambda line: line.access_mode == "deny"
            ).user_id.ids
            # Round 5 sudo audit (2026-11-24): no sudo() here. The only
            # callers are the member-line create/write/unlink below,
            # whose write access is administrator-only (see
            # security/ir.model.access.csv), and administrators already
            # hold full write on the number. The values are derived
            # only from this number's own member lines, so dropping
            # sudo() changes nothing for admins and fails closed for
            # any future non-admin caller instead of silently writing
            # the number record.
            number.write(
                {
                    "allowed_user_ids": [Command.set(allowed_ids)],
                    "denied_user_ids": [Command.set(denied_ids)],
                }
            )

    @api.model_create_multi
    def create(self, vals_list):
        batch_keys = set()
        for values in vals_list:
            values["phone_normalized"] = normalize_phone(values.get("phone_number"))
            if not values["phone_normalized"]:
                raise ValidationError(_("Enter a valid WhatsApp phone number."))
            company_id = values.get("company_id") or self.env.company.id
            key = (company_id, values["phone_normalized"])
            if key in batch_keys or self.search_count(
                [("company_id", "=", company_id), ("phone_normalized", "=", key[1])],
                limit=1,
            ):
                raise ValidationError(_("This WhatsApp number already exists for the company."))
            batch_keys.add(key)
        return super().create(vals_list)

    def write(self, values):
        values = dict(values)
        if "phone_number" in values:
            values["phone_normalized"] = normalize_phone(values["phone_number"])
            if not values["phone_normalized"]:
                raise ValidationError(_("Enter a valid WhatsApp phone number."))
        if "phone_normalized" in values or "company_id" in values:
            for number in self:
                company_id = values.get("company_id", number.company_id.id)
                phone_normalized = values.get("phone_normalized", number.phone_normalized)
                if self.search_count(
                    [
                        ("id", "!=", number.id),
                        ("company_id", "=", company_id),
                        ("phone_normalized", "=", phone_normalized),
                    ],
                    limit=1,
                ):
                    raise ValidationError(
                        _("This WhatsApp number already exists for the company.")
                    )
        return super().write(values)

    @api.constrains("company_id", "primary_team_id", "allowed_team_ids")
    def _check_team_companies(self):
        for number in self:
            teams = number.primary_team_id | number.allowed_team_ids
            if any(team.company_id != number.company_id for team in teams):
                raise ValidationError(_("All WhatsApp teams must belong to the number company."))

    @api.constrains("attachment_limit_mb")
    def _check_attachment_global_cap(self):
        raw_cap = self.env["ir.config_parameter"].sudo().get_param(
            "flousflow_whatsapp.attachment_global_cap_mb", "10"
        )
        try:
            global_cap = max(1, int(raw_cap))
        except (TypeError, ValueError):
            global_cap = 10
        for number in self:
            if number.attachment_limit_mb > global_cap:
                raise ValidationError(
                    _("The attachment limit cannot exceed the global cap of %s MB.", global_cap)
                )

    def user_can_access(self, user=None):
        self.ensure_one()
        user = user or self.env.user
        if user.has_group("flousflow_whatsapp.group_whatsapp_admin"):
            return self.company_id in user.company_ids
        if self.company_id not in user.company_ids or user in self.denied_user_ids:
            return False
        if user in self.allowed_user_ids:
            return True
        teams = self.primary_team_id | self.allowed_team_ids
        return user in teams.member_ids or user in teams.supervisor_ids

    def user_can_view(self, user=None):
        """Read access to this number's conversations and messages.

        Agents keep the strict membership check in
        :meth:`user_can_access` (which is also the send gate). An
        Executive Viewer reads every number of the companies they are
        allowed in -- the same company-wide read scope their record
        rules already grant -- unless explicitly denied on the number.
        Sending is unaffected: ``queue_outbound`` still requires the
        assigned agent and the conversation write lock.
        """
        self.ensure_one()
        user = user or self.env.user
        if self.user_can_access(user):
            return True
        if not user.has_group("flousflow_whatsapp.group_whatsapp_executive"):
            return False
        if self.company_id not in user.company_ids or user in self.denied_user_ids:
            return False
        return True

    @api.depends("work_calendar_id", "primary_team_id.work_calendar_id")
    def _compute_effective_work_calendar(self):
        for number in self:
            number.effective_work_calendar_id = (
                number.work_calendar_id or number.primary_team_id.work_calendar_id
            )

    def is_working_now(self, now=None):
        """True when the number's effective working-hours calendar is on duty.

        No calendar on the number or on its primary team means always
        working: existing numbers without a calendar keep routing
        exactly as before.
        """
        self.ensure_one()
        calendar = self.work_calendar_id or self.primary_team_id.work_calendar_id
        return self.env["flousflow.whatsapp.team"]._calendar_is_working(calendar, now=now)


class FlousflowWhatsappNumberMember(models.Model):
    _name = "flousflow.whatsapp.number.member"
    _description = "Flous Flow WhatsApp Number User Rule"
    _order = "number_id, user_id, id"
    _check_company_auto = True

    number_id = fields.Many2one(
        "flousflow.whatsapp.number",
        required=True,
        ondelete="cascade",
        index=True,
    )
    company_id = fields.Many2one(
        related="number_id.company_id",
        store=True,
        index=True,
    )
    user_id = fields.Many2one(
        "res.users",
        required=True,
        ondelete="cascade",
        check_company=True,
        domain="[('share', '=', False)]",
    )
    access_mode = fields.Selection(
        [("allow", "Allow"), ("deny", "Deny")],
        required=True,
        default="allow",
    )
    active = fields.Boolean(default=True)

    _number_user_unique = models.Constraint(
        "UNIQUE(number_id, user_id)",
        "A user can have only one direct rule per WhatsApp number.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.number_id._sync_direct_users()
        return records

    def write(self, values):
        numbers = self.number_id
        result = super().write(values)
        (numbers | self.number_id)._sync_direct_users()
        return result

    def unlink(self):
        numbers = self.number_id
        result = super().unlink()
        numbers._sync_direct_users()
        return result
