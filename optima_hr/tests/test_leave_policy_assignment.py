from unittest.mock import patch

import frappe
from frappe.model.base_document import get_controller
from frappe.tests.utils import FrappeTestCase
from frappe.utils import getdate
from hrms.hr.doctype.leave_policy_assignment.leave_policy_assignment import LeavePolicyAssignment


class TestDailyEarnedLeave(FrappeTestCase):
	def setUp(self):
		frappe.flags.current_date = getdate("2026-03-02")
		self.addCleanup(frappe.flags.pop, "current_date", None)

	def get_leaves(self, frequency="Daily", date_of_joining="2020-01-01", effective_from="2026-01-01"):
		assignment = frappe.new_doc("Leave Policy Assignment")
		assignment.effective_from = effective_from
		assignment.effective_to = "2026-12-31"
		leave_details = frappe._dict(earned_leave_frequency=frequency, rounding="", allocate_on_day="First Day")
		return assignment.get_leaves_for_passed_period(365, leave_details, getdate(date_of_joining))

	def test_leave_is_earned_for_each_day_passed(self):
		"""Does an employee get one day's share of leave for every day since the period began?"""
		self.assertEqual(self.get_leaves(), 60)

	def test_days_before_joining_earn_nothing(self):
		"""Does someone who joined during the period earn leave only from the day they joined?"""
		self.assertEqual(self.get_leaves(date_of_joining="2026-02-20"), 10)

	def test_period_that_has_not_started_earns_nothing(self):
		"""Is the balance zero, not negative, when the policy starts later?"""
		self.assertEqual(self.get_leaves(effective_from="2026-04-01"), 0)

	def test_other_frequencies_are_left_to_hrms(self):
		"""Does monthly leave still use the HRMS calculation?"""
		with patch.object(LeavePolicyAssignment, "get_leaves_for_passed_period", return_value=7) as hrms:
			self.assertEqual(self.get_leaves(frequency="Monthly"), 7)

		hrms.assert_called_once()

	def test_controller_can_be_loaded(self):
		"""Can the form open with the installed HRMS version?"""
		self.assertTrue(issubclass(get_controller("Leave Policy Assignment"), LeavePolicyAssignment))
