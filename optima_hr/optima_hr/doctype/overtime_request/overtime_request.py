# Copyright (c) 2026, IT Systematic Company and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from optima_hr.optima_hr.utils import create_additional_salary, get_employee_salary

DEFAULT_SHIFT_HOURS = 8


class OvertimeRequest(Document):
	def validate(self):
		self.set_amount()

	def set_amount(self):
		"""hours x hourly rate x multiplier. The hourly rate comes from the salary unless it was entered."""
		if not flt(self.hourly_rate):
			self.hourly_rate = flt(
				get_employee_salary(self.employee, "employee_salary") / 30 / self.get_shift_hours(),
				self.precision("hourly_rate"),
			)
		self.amount = flt(
			flt(self.hours) * flt(self.hourly_rate) * (flt(self.rate_multiplier) or 1), self.precision("amount")
		)
		if not self.payroll_date:
			self.payroll_date = self.overtime_date

	def get_shift_hours(self):
		"""Duration of the employee's default shift in Optima HR Setting, else 8 hours."""
		company, shift = frappe.db.get_value("Employee", self.employee, ["company", "default_shift"])
		hours = shift and frappe.db.get_value(
			"Enable Shift Types",
			{"parent": company, "parentfield": "enable_shift_types", "shift_type": shift},
			"shift_duration",
		)
		return flt(hours) or DEFAULT_SHIFT_HOURS

	def on_submit(self):
		"""An approved request is paid in the payroll of its payroll date."""
		if self.additional_salary or not flt(self.amount):
			return
		company = frappe.db.get_value("Employee", self.employee, "company")
		component = frappe.db.get_value(
			"Optima HR Setting", {"company": company}, "default_salary_component_for_over_time"
		)
		if not component:
			frappe.msgprint(
				_("Please Set {0} In Optima HR Setting").format(_("Default Salary Component For Over Time")),
				indicator="orange",
				alert=True,
			)
			return
		additional_salary = create_additional_salary(
			employee=self.employee,
			posting_date=self.payroll_date,
			amount=self.amount,
			salary_component=component,
			ref_doctype=self.doctype,
			ref_docname=self.name,
		)
		self.db_set("additional_salary", additional_salary.name)

	def on_cancel(self):
		if self.additional_salary and frappe.db.get_value("Additional Salary", self.additional_salary, "docstatus") == 1:
			frappe.get_doc("Additional Salary", self.additional_salary).cancel()
