"""Overtime on attendance is calculated by HRMS v16 (Shift Type "Allow Overtime", Overtime Type, Overtime Slip).

Removes what Optima HR used for its own calculation: the "Overtime" brackets table on Shift Type and its rows.
Additional Salaries already created from attendance are left as they are.
"""

import frappe


def execute():
	if frappe.db.exists("Custom Field", "Shift Type-overtime"):
		frappe.delete_doc("Custom Field", "Shift Type-overtime", ignore_permissions=True, force=True)

	if frappe.db.exists("Custom Field", "Shift Type-column_break_41"):
		frappe.db.set_value("Custom Field", "Shift Type-column_break_41", "insert_after", "early_checkout")

	if frappe.db.table_exists("Auto Attendance Settings"):
		frappe.db.delete("Auto Attendance Settings", {"parenttype": "Shift Type", "parentfield": "overtime"})

	frappe.clear_cache(doctype="Shift Type")
