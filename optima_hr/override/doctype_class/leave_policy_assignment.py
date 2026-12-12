import frappe
from frappe.utils import date_diff, getdate
from hrms.hr.doctype.leave_policy_assignment.leave_policy_assignment import LeavePolicyAssignment

from optima_hr.optima_hr.utils import custom_get_monthly_earned_leave

DAILY = "Daily"


class OptimaHRLeavePolicyAssignment(LeavePolicyAssignment):
	"""Adds the Daily earned leave frequency to HRMS; every other frequency is left to HRMS.

	HRMS v16 replaced get_leaves_for_passed_months by get_leaves_for_passed_period and plans the
	allocations in a schedule."""

	def get_leaves_for_passed_period(self, annual_allocation, leave_details, date_of_joining):
		if leave_details.earned_leave_frequency != DAILY:
			return super().get_leaves_for_passed_period(annual_allocation, leave_details, date_of_joining)

		current_date, from_date = self.get_current_and_from_date(date_of_joining)
		days_passed = max(date_diff(current_date, from_date), 0)
		daily_leave = custom_get_monthly_earned_leave(
			date_of_joining, annual_allocation, DAILY, leave_details.rounding, pro_rated=False
		)
		return daily_leave * days_passed

	def get_earned_leave_schedule(self, annual_allocation, leave_details, date_of_joining, new_leaves_allocated):
		if leave_details.earned_leave_frequency == DAILY:
			# optima_hr.tasks.daily allocates the coming days. One row for the days already passed is enough for the
			# scheduled job of HRMS to skip the allocation: without a schedule it looks up the frequency and fails.
			return [{
				"allocation_date": getdate(frappe.flags.current_date),
				"number_of_leaves": new_leaves_allocated,
				"is_allocated": 1,
				"allocated_via": "Leave Policy Assignment",
				"attempted": 1,
			}]
		return super().get_earned_leave_schedule(
			annual_allocation, leave_details, date_of_joining, new_leaves_allocated
		)
