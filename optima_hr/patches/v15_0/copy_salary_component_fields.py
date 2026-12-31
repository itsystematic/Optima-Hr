"""Copy the hr_ksa values on Salary Component to the optima_hr fields.

optima_hr reads only the new names. A value already set in a new field is kept.
"""

import frappe

NEW_FIELD_BY_OLD = {
	"custom_salary_effect": "salary_effect",
	"custom_absent": "absent",
	"custom_hours": "hours",
	"custom_percent": "percent",
	"custom_for_account_total_in_salary_effect_": "is_account_total_in_salary_effect",
	"custom_is_salary_structure_assignment_componant": "is_salary_structure_assignment_componant",
	"custom_ssa_name": "ssa_name",
}


def execute():
	columns = frappe.db.get_table_columns("Salary Component")
	fields = {old: new for old, new in NEW_FIELD_BY_OLD.items() if old in columns and new in columns}
	if not fields:
		return

	for component in frappe.get_all("Salary Component", fields=["name", *fields, *fields.values()]):
		if values := get_values_to_copy(component, fields):
			frappe.db.set_value("Salary Component", component.name, values, update_modified=False)


def get_values_to_copy(component, fields):
	return {new: component[old] for old, new in fields.items() if component[old] and not component[new]}
