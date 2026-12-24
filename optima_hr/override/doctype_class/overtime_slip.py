"""Overtime Slip with Overtime Request approval (Optima HR Setting "Enable Overtime Request").

When the setting is on, a slip only takes attendance overtime that has an approved Overtime Request, and each
row pays the lower of the actual and the approved hours (within the Overtime Type's maximum). Rates,
multipliers and the Additional Salary stay with HRMS. When the setting is off, this is HRMS's own slip.
"""

import frappe
from frappe import _
from frappe.utils import flt
from hrms.hr.doctype.overtime_slip.overtime_slip import OvertimeSlip

from optima_hr.optima_hr.doctype.overtime_request.overtime_request import (
	get_approved_requests,
	is_enabled,
	payable_hours,
	validate_all_requests_decided,
)


class OptimaOvertimeSlip(OvertimeSlip):
	def requests_enabled(self):
		return is_enabled(self.company)

	def validate(self):
		super().validate()
		if self.requests_enabled():
			self.validate_overtime_requests()

	@frappe.whitelist(methods=["POST"])
	def get_emp_and_overtime_details(self):
		if self.requests_enabled():
			validate_all_requests_decided([self.employee], self.start_date, self.end_date)
		return super().get_emp_and_overtime_details()

	def create_overtime_details_row_for_attendance(self, records):
		if not self.requests_enabled():
			return super().create_overtime_details_row_for_attendance(records)

		self.overtime_details = []
		approved = get_approved_requests([self.employee], self.start_date, self.end_date)
		maximum = {}
		for record in records:
			request = approved.get(record.name)
			if not request:
				continue
			if record.overtime_type not in maximum:
				maximum[record.overtime_type] = frappe.db.get_value(
					"Overtime Type", record.overtime_type, "maximum_overtime_hours_allowed"
				)
			hours = payable_hours(record.actual_overtime_duration, request.approved_hours, maximum[record.overtime_type])
			if hours > 0:
				self.append(
					"overtime_details",
					{
						"reference_document": record.name,
						"date": record.attendance_date,
						"overtime_type": record.overtime_type,
						"overtime_duration": hours,
						"standard_working_hours": record.standard_working_hours,
						"overtime_request": request.name,
						"actual_hours": flt(record.actual_overtime_duration),
						"approved_hours": flt(request.approved_hours),
					},
				)

	def validate_overtime_requests(self):
		"""Every row needs an approved request for its attendance; hours are always recalculated, never typed."""
		approved = get_approved_requests([self.employee], self.start_date, self.end_date)
		maximum = {}
		total = 0.0
		for row in self.overtime_details:
			request = approved.get(row.reference_document) if row.reference_document else None
			if not request:
				frappe.throw(
					_("Row {0}: overtime on {1} has no approved Overtime Request").format(row.idx, row.date),
					title=_("Overtime Not Approved"),
				)
			actual = flt(frappe.db.get_value("Attendance", row.reference_document, "actual_overtime_duration"))
			if row.overtime_type not in maximum:
				maximum[row.overtime_type] = frappe.db.get_value(
					"Overtime Type", row.overtime_type, "maximum_overtime_hours_allowed"
				)
			row.overtime_request = request.name
			row.actual_hours = actual
			row.approved_hours = flt(request.approved_hours)
			row.overtime_duration = payable_hours(actual, request.approved_hours, maximum[row.overtime_type])
			total += row.overtime_duration
		self.total_overtime_duration = total

	def on_submit(self):
		super().on_submit()
		self.set_paid_slip_on_requests(self.name)

	def on_cancel(self):
		self.set_paid_slip_on_requests(None)

	def set_paid_slip_on_requests(self, slip):
		for row in self.overtime_details:
			if row.get("overtime_request"):
				frappe.db.set_value("Overtime Request", row.overtime_request, "overtime_slip", slip)
