from frappe.utils import date_diff
from hrms.hr.doctype.leave_policy_assignment.leave_policy_assignment import LeavePolicyAssignment

from optima_hr.optima_hr.utils import custom_get_monthly_earned_leave


class OptimaHRLeavePolicyAssignment(LeavePolicyAssignment):
	"""Adds the Daily frequency to earned leave. HRMS handles the other frequencies."""

	def get_leaves_for_passed_period(self, annual_allocation, leave_details, date_of_joining):
		if leave_details.earned_leave_frequency != "Daily":
			return super().get_leaves_for_passed_period(annual_allocation, leave_details, date_of_joining)

		current_date, from_date = self.get_current_and_from_date(date_of_joining)
		days_passed = max(date_diff(current_date, from_date), 0)
		daily_leave = custom_get_monthly_earned_leave(
			date_of_joining,
			annual_allocation,
			leave_details.earned_leave_frequency,
			leave_details.rounding,
			pro_rated=False,
		)

		return daily_leave * days_passed
