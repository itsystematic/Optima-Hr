# Copyright (c) 2026, IT Systematic Company and Contributors
# See license.txt
"""Payroll, payments and the v16 request DocTypes against the current HRMS / ERPNext v16."""

from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import UnitTestCase
from frappe.utils import getdate
from hrms.payroll.doctype.salary_slip.salary_slip import SalarySlip

from optima_hr.optima_hr import utils
from optima_hr.optima_hr.doctype.overtime_request import overtime_request
from optima_hr.override.doctype_class import payment_entry, salary_slip
from optima_hr.override.doctype_class.leave_policy_assignment import OptimaHRLeavePolicyAssignment
from optima_hr.override.doctype_class.payment_entry import OptimaPaymentEntry
from optima_hr.override.doctype_class.salary_slip import CustomSalarySlip, _with_half_day_holidays


class TestSalarySlipDayCount(UnitTestCase):
	def test_half_day_holidays_passed_to_current_hrms(self):
		def method(holidays, half_day_holidays, fraction):
			return holidays, half_day_holidays, fraction

		self.assertEqual(_with_half_day_holidays(method, ["a"], ["b"], 0.5), (["a"], ["b"], 0.5))

	def test_older_hrms_gets_one_holiday_list(self):
		def method(holidays, fraction):
			return holidays, fraction

		self.assertEqual(_with_half_day_holidays(method, ["a"], ["b"], 0.5), (["a", "b"], 0.5))

	def payment_days(self, based_on, **methods):
		slip = frappe.new_doc("Salary Slip")
		self.assertIsInstance(slip, CustomSalarySlip)
		slip.update({"employee": "_T-Employee", "start_date": "2026-07-01", "end_date": "2026-07-31"})
		settings = frappe._dict(
			payroll_based_on=based_on, include_holidays_in_total_working_days=1, consider_marked_attendance_on_holidays=1,
			daily_wages_fraction_for_half_day=0.5, consider_unmarked_attendance_as="Present",
		)
		with patch.object(salary_slip.frappe, "get_cached_value", return_value=settings), patch.multiple(
			slip.__class__, joining_date=None, relieving_date=None, actual_start_date=slip.start_date, actual_end_date=slip.end_date,
			get_holidays_for_employee=lambda *args: [], **methods
		):
			slip.get_working_days_details()
		return slip.payment_days

	def test_attendance_based_month_has_30_days_less_absences(self):
		def lwp_and_absent(self, holidays, half_day_holidays, fraction, on_holidays):
			return 1, 2

		self.assertEqual(
			self.payment_days(
				"Attendance", calculate_lwp_ppl_and_absent_days_based_on_attendance=lwp_and_absent,
				get_half_absent_days=lambda *args: 0,
			),
			27,
		)

	def test_settled_vacation_is_not_paid_again(self):
		"""Leave Dues marks the days of the vacation Absent, with the leave type still on them."""
		rows = [frappe._dict(attendance_date=f"2026-07-{day:02d}", status="Absent", leave_type="_T-Annual", half_day_status=None)
			for day in range(1, 22)]
		with patch.object(SalarySlip, "get_employee_attendance", return_value=rows), patch.object(
			SalarySlip, "get_leave_type_map", return_value={}
		):
			self.assertEqual(self.payment_days("Attendance", get_half_absent_days=lambda *args: 0), 9)

	def test_leave_based_month_has_30_days_less_unpaid_leave(self):
		def lwp(self, holidays, half_day_holidays, working_days_list, fraction):
			return 3

		self.assertEqual(self.payment_days("Leave", calculate_lwp_or_ppl_based_on_leave_application=lwp), 27)


class TestOptimaPaymentEntry(UnitTestCase):
	def test_override_is_registered(self):
		self.assertIsInstance(frappe.new_doc("Payment Entry"), OptimaPaymentEntry)

	def test_employee_payments_accept_optima_and_hrms_documents(self):
		pe = frappe.new_doc("Payment Entry")
		pe.party_type = "Employee"
		valid = pe.get_valid_reference_doctypes()
		for doctype in ("Leave Dues", "End of Service Benefits", "Employee Advance", "Leave Encashment"):
			self.assertIn(doctype, valid)
		pe.party_type = "Supplier"
		self.assertNotIn("Leave Dues", pe.get_valid_reference_doctypes())

	def test_payment_button_sets_exchange_rate_before_amounts(self):
		calls = MagicMock()
		leave_dues = {"doctype": "Leave Dues", "name": "LD-1", "employee": "_T-Employee", "company": "_T-Company",
			"total_dues_amount": 100, "paid_amount": 0}
		with patch.object(utils, "get_party_account", return_value="_T-Payable"), patch.multiple(
			OptimaPaymentEntry,
			setup_party_account_field=MagicMock(), set_missing_values=MagicMock(), set_missing_ref_details=MagicMock(),
			set_exchange_rate=calls.rate, set_amounts=calls.amounts,
		):
			pe = utils.create_payment_entry(frappe.as_json(leave_dues))
		self.assertEqual([name for name, *_args in calls.mock_calls], ["rate", "amounts"])
		self.assertEqual((pe.paid_amount, pe.references[0].allocated_amount), (100, 100))

	def test_paid_amount_refreshed_once_per_document(self):
		pe = frappe.new_doc("Payment Entry")
		for doctype, name in (("Leave Dues", "LD-1"), ("Leave Dues", "LD-1"), ("Employee Advance", "EA-1")):
			pe.append("references", {"reference_doctype": doctype, "reference_name": name})
		doc = MagicMock()
		with patch.object(payment_entry.frappe, "get_doc", return_value=doc) as get_doc:
			pe.update_optima_paid_amounts()
		get_doc.assert_called_once_with("Leave Dues", "LD-1")
		doc.set_total_advance_paid.assert_called_once_with()


class TestDailyEarnedLeave(UnitTestCase):
	def assignment(self):
		doc = frappe.new_doc("Leave Policy Assignment")
		self.assertIsInstance(doc, OptimaHRLeavePolicyAssignment)
		doc.update({"effective_from": "2026-01-01", "effective_to": "2026-12-31"})
		return doc

	def details(self, frequency):
		return frappe._dict(earned_leave_frequency=frequency, rounding="", allocate_on_day="First Day")

	def test_daily_leave_for_the_days_passed(self):
		with self.change_flags("2026-01-31"):
			leaves = self.assignment().get_leaves_for_passed_period(365, self.details("Daily"), getdate("2020-01-01"))
			late_joiner = self.assignment().get_leaves_for_passed_period(365, self.details("Daily"), getdate("2026-01-21"))
		self.assertEqual((leaves, late_joiner), (30, 10))

	def test_daily_allocation_is_skipped_by_the_hrms_job(self):
		with self.change_flags("2026-01-31"):
			schedule = self.assignment().get_earned_leave_schedule(365, self.details("Daily"), getdate("2020-01-01"), 30)
		self.assertEqual([(row["number_of_leaves"], row["is_allocated"], row["attempted"]) for row in schedule], [(30, 1, 1)])

	def test_monthly_leave_stays_with_hrms(self):
		with self.change_flags("2026-03-15"):
			leaves = self.assignment().get_leaves_for_passed_period(12, self.details("Monthly"), getdate("2020-01-01"))
		self.assertEqual(leaves, 3)

	@contextmanager
	def change_flags(self, date):
		frappe.flags.current_date = getdate(date)
		try:
			yield
		finally:
			frappe.flags.current_date = None


class TestRequests(UnitTestCase):
	def overtime(self, **values):
		doc = frappe.new_doc("Overtime Request")
		doc.update({"employee": "_T-Employee", "overtime_date": "2026-07-05", "requested_hours": 2, **values})
		return doc

	def test_overtime_paid_hours_are_the_lower_of_actual_and_approved(self):
		self.assertEqual(overtime_request.payable_hours(3, 2), 2)
		self.assertEqual(overtime_request.payable_hours(3, 4), 3)
		self.assertEqual(overtime_request.payable_hours(5, 5, maximum_hours=4), 4)
		self.assertEqual(overtime_request.payable_hours(0, 2), 0)
		self.assertEqual(overtime_request.payable_hours(3, 0), 0)

	def test_approved_hours_follow_the_request_before_the_hr_step(self):
		doc = self.overtime(workflow_state="Pending Line Manager Approval", approved_hours=1)
		with patch.object(doc.__class__, "get_doc_before_save", return_value=None):
			doc.set_approved_hours()
		self.assertEqual(doc.approved_hours, 2)

	def test_hr_manager_can_change_approved_hours(self):
		doc = self.overtime(workflow_state="Pending HR Approval", approved_hours=1.5)
		with patch.object(doc.__class__, "get_doc_before_save", return_value=None):
			doc.set_approved_hours()
		self.assertEqual(doc.approved_hours, 1.5)

	def test_approved_hours_kept_when_hr_approves(self):
		# on Approve the document already carries the next state; the HR step is the state before the save
		doc = self.overtime(workflow_state="Approved", approved_hours=1.5)
		before = frappe._dict(workflow_state="Pending HR Approval")
		with patch.object(doc.__class__, "get_doc_before_save", return_value=before):
			doc.set_approved_hours()
		self.assertEqual(doc.approved_hours, 1.5)

	def test_requested_hours_must_be_positive(self):
		doc = self.overtime(requested_hours=0)
		with self.assertRaises(frappe.ValidationError):
			doc.validate()

	def test_warning_when_approved_day_has_no_actual_overtime(self):
		doc = self.overtime(workflow_state="Approved", actual_hours=0)
		with patch.object(overtime_request.frappe, "msgprint") as msgprint:
			doc.warn_if_nothing_to_pay()
		msgprint.assert_called_once()

		doc = self.overtime(workflow_state="Approved", actual_hours=2)
		with patch.object(overtime_request.frappe, "msgprint") as msgprint:
			doc.warn_if_nothing_to_pay()
			doc.update({"workflow_state": "Pending Line Manager Approval", "actual_hours": 0})
			doc.warn_if_nothing_to_pay()
		msgprint.assert_not_called()

	def test_salary_fields_sent_by_a_form(self):
		with patch.object(utils.frappe.db, "get_all", return_value=[(700, 300)]) as get_all:
			total = utils.get_total_amount_for_salary_structure_assignment("_T-Employee", '["base", "allowance"]')
		self.assertEqual(total, 1000)
		self.assertEqual(get_all.call_args.args[2], ["base", "allowance"])

	def test_additional_salary_is_rounded(self):
		additional_salary = frappe.new_doc("Additional Salary")
		with patch.object(utils.frappe, "new_doc", return_value=additional_salary), patch.multiple(
			additional_salary.__class__, save=MagicMock(), submit=MagicMock()
		):
			utils.create_additional_salary(employee="_T-Employee", amount=38.117647059)
		self.assertEqual(additional_salary.amount, 38.12)

	def test_housing_unit_counts_its_occupants(self):
		unit = frappe.new_doc("Housing Unit")
		unit.update({"unit_name": "_T-Unit", "occupants": [{"employee": "a"}, {"employee": "b"}]})
		unit.validate()
		self.assertEqual(unit.occupied, 2)
