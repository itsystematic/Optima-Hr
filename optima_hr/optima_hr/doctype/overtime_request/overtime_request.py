# Copyright (c) 2026, IT Systematic Company and contributors
# For license information, please see license.txt

"""Overtime Request: approval of overtime hours. It calculates nothing.

HRMS v16 owns the calculation (Overtime Type → Attendance → Overtime Slip → Additional Salary). When
"Enable Overtime Request" is on in Optima HR Setting, an Overtime Slip only pays attendance overtime that
has an approved request, and it pays the lower of the actual and the approved hours. When it is off,
HRMS works as shipped.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_link_to_form

APPROVED = "Approved"
FIRST_REVIEW_STATE = "Pending Line Manager Approval"
HR_REVIEW_STATE = "Pending HR Approval"


class OvertimeRequest(Document):
	def validate(self):
		if flt(self.requested_hours) <= 0:
			frappe.throw(_("Requested Hours must be greater than 0"))
		self.validate_one_request_per_day()
		self.link_attendance()
		self.set_approved_hours()
		self.warn_if_nothing_to_pay()

	def validate_one_request_per_day(self):
		other = frappe.db.get_value(
			"Overtime Request",
			{
				"employee": self.employee,
				"overtime_date": self.overtime_date,
				"docstatus": ("!=", 2),
				"name": ("!=", self.name),
			},
		)
		if other:
			frappe.throw(
				_("Overtime Request {0} already exists for {1} on {2}").format(
					get_link_to_form("Overtime Request", other), self.employee_name or self.employee, self.overtime_date
				)
			)

	def link_attendance(self):
		"""Take the attendance of that day, with the overtime HRMS measured on it."""
		attendance = frappe.db.get_value(
			"Attendance",
			{"employee": self.employee, "attendance_date": self.overtime_date, "docstatus": 1},
			["name", "overtime_type", "actual_overtime_duration"],
			as_dict=True,
		)
		self.attendance = attendance.name if attendance else None
		self.overtime_type = attendance.overtime_type if attendance else None
		self.actual_hours = flt(attendance.actual_overtime_duration) if attendance else 0

	def set_approved_hours(self):
		"""Approved hours follow the requested hours until the HR Manager step, where HR can change them.

		The state before this save counts too: when HR presses Approve, the document already carries the next state.
		"""
		before = self.get_doc_before_save()
		at_hr_step = HR_REVIEW_STATE in (self.workflow_state, before and before.workflow_state)
		if not at_hr_step or self.approved_hours is None:
			self.approved_hours = self.requested_hours
		if flt(self.approved_hours) < 0:
			frappe.throw(_("Approved Hours cannot be negative"))

	def warn_if_nothing_to_pay(self):
		"""At HR review and approval: say so when the attendance of that day shows no overtime (warning only)."""
		if self.workflow_state not in (HR_REVIEW_STATE, APPROVED) or flt(self.actual_hours) > 0:
			return
		if self.attendance:
			reason = _("Attendance {0} shows no overtime for this day.").format(
				get_link_to_form("Attendance", self.attendance)
			)
		else:
			reason = _("There is no submitted attendance for this day yet.")
		frappe.msgprint(
			reason + " " + _("The Overtime Slip pays only overtime recorded on the attendance, so this request pays nothing unless that changes."),
			title=_("No Actual Overtime"),
			indicator="orange",
		)


# ------------------------------------------------------------------ settings


def is_enabled(company) -> bool:
	"""True when overtime must be approved by an Overtime Request before an Overtime Slip pays it."""
	return bool(
		company and frappe.db.get_value("Optima HR Setting", {"company": company}, "enable_overtime_request")
	)


# ------------------------------------------------------------------ attendance → request


def sync_from_attendance(attendance, method=None):
	"""Attendance on_submit: link the employee's request of that day, or create one when HRMS found overtime."""
	if not is_enabled(attendance.company):
		return

	has_overtime = attendance.overtime_type and flt(attendance.actual_overtime_duration) > 0
	name = frappe.db.get_value(
		"Overtime Request",
		{"employee": attendance.employee, "overtime_date": attendance.attendance_date, "docstatus": ("!=", 2)},
	)
	if name:
		frappe.db.set_value(
			"Overtime Request",
			name,
			{
				"attendance": attendance.name,
				"overtime_type": attendance.overtime_type,
				"actual_hours": flt(attendance.actual_overtime_duration),
			},
		)
		return
	if not has_overtime:
		return

	hours = flt(attendance.actual_overtime_duration)
	request = frappe.get_doc(
		{
			"doctype": "Overtime Request",
			"employee": attendance.employee,
			"overtime_date": attendance.attendance_date,
			"requested_hours": hours,
			"approved_hours": hours,
			"is_system_generated": 1,
			"reason": _("Created from attendance {0}").format(attendance.name),
		}
	)
	request.insert(ignore_permissions=True)
	# a new document can only start in the workflow's first state; there is no employee step for a
	# system generated request, so it goes straight to the first review
	if request.workflow_state != FIRST_REVIEW_STATE and frappe.db.exists("Workflow State", FIRST_REVIEW_STATE):
		request.db_set("workflow_state", FIRST_REVIEW_STATE)


def unlink_from_attendance(attendance, method=None):
	"""Attendance on_cancel: drop an open system generated request, unlink a manual one.

	A submitted request links the attendance, so Frappe already refuses to cancel that attendance.
	"""
	for request in frappe.get_all(
		"Overtime Request",
		filters={"attendance": attendance.name, "docstatus": 0},
		fields=["name", "is_system_generated"],
	):
		if request.is_system_generated:
			frappe.delete_doc("Overtime Request", request.name, ignore_permissions=True, force=True)
		else:
			frappe.db.set_value(
				"Overtime Request", request.name, {"attendance": None, "overtime_type": None, "actual_hours": 0}
			)


# ------------------------------------------------------------------ payroll


def get_undecided_requests(employees, start_date, end_date):
	"""Requests of the period that are not submitted yet (not Approved / Rejected)."""
	if not employees:
		return []
	return frappe.get_all(
		"Overtime Request",
		filters={
			"employee": ("in", employees),
			"overtime_date": ("between", [start_date, end_date]),
			"docstatus": 0,
		},
		fields=["name", "employee_name", "overtime_date", "workflow_state"],
		order_by="employee_name, overtime_date",
	)


def validate_all_requests_decided(employees, start_date, end_date):
	undecided = get_undecided_requests(employees, start_date, end_date)
	if not undecided:
		return
	rows = "".join(
		"<li>{0}: {1}, {2} ({3})</li>".format(
			get_link_to_form("Overtime Request", r.name), r.employee_name, r.overtime_date, r.workflow_state or _("Draft")
		)
		for r in undecided
	)
	frappe.throw(
		_("Every Overtime Request between {0} and {1} must be approved or rejected first:").format(start_date, end_date)
		+ f"<ul>{rows}</ul>",
		title=_("Overtime Requests Not Decided"),
	)


def get_approved_requests(employees, start_date, end_date):
	"""{attendance: request} for approved requests of the period that are linked to an attendance."""
	if not employees:
		return {}
	requests = frappe.get_all(
		"Overtime Request",
		filters={
			"employee": ("in", employees),
			"overtime_date": ("between", [start_date, end_date]),
			"docstatus": 1,
			"workflow_state": APPROVED,
			"attendance": ("is", "set"),
		},
		fields=["name", "employee", "attendance", "approved_hours", "actual_hours"],
	)
	return {r.attendance: r for r in requests}


def payable_hours(actual_hours, approved_hours, maximum_hours=0):
	"""Hours the Overtime Slip pays: the lower of the actual and the approved hours, within the type's maximum."""
	hours = min(flt(actual_hours), flt(approved_hours))
	if flt(maximum_hours) > 0:
		hours = min(hours, flt(maximum_hours))
	return max(hours, 0)
