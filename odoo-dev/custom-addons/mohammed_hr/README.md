# Mohammed HR for Odoo 19 Community - v0.2.0

## Added in v0.2
- Enterprise-inspired backend dashboard with employee, payroll, loan and adjustment indicators.
- Employee menu.
- Reports menu with pivot/graph analysis for payroll, loans and adjustments, plus paid payslips list.
- Company accounting setup entry under Settings (system administrators only).
- Arabic RTL dashboard layout.

## Installation
Copy `mohammed_hr` into a directory in `addons_path`, restart Odoo, update Apps list, then install/upgrade Mohammed HR.

## Notes
- Dashboard figures summarize currently accessible records; payroll totals are across all payslips in the database, not a date-filtered monthly total yet.
- Accounting configuration is maintained on the company form in the Mohammed HR tab.
- Validate journal/account mapping and test on a disposable database before posting real accounting entries.
- This module is a functional foundation, not a substitute for local payroll/legal compliance review.
