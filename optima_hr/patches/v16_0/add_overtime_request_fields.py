"""Overtime Slip rows show the Overtime Request that approved them, with the actual and approved hours."""

from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from optima_hr.install import OVERTIME_DETAILS_FIELDS


def execute():
	create_custom_fields({"Overtime Details": OVERTIME_DETAILS_FIELDS}, update=True)
