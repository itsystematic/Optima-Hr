from unittest.mock import Mock

import frappe
from frappe.tests.utils import FrappeTestCase

from optima_hr.override.doctype_class.payroll_entry import OptimaPayrollEntry

ROWS = [
	frappe._dict(additional_salary="ADS-ADVANCE"),
	frappe._dict(additional_salary="ADS-OTHER"),
	frappe._dict(additional_salary=None),
]


class TestPayrollEntryAdvances(FrappeTestCase):
	def test_hrms_with_one_lookup_for_all_rows(self):
		"""Does the salary entry find employee advances on HRMS 15.64.11 and later?"""
		advances = {"ADS-ADVANCE": frappe._dict(employee_advance="EAD-1", advance_account="Advances")}
		payroll = Mock(spec=["get_advance_deductions"])
		payroll.get_advance_deductions.return_value = advances

		self.assertEqual(OptimaPayrollEntry.get_employee_advances(payroll, "deductions", ROWS), advances)

	def test_hrms_with_one_lookup_per_row(self):
		"""Does it find the same advances on HRMS 15.64.10 and earlier?"""
		payroll = Mock(spec=["get_advance_deduction"])
		payroll.get_advance_deduction.side_effect = lambda component_type, row: (
			"EAD-1" if row.additional_salary == "ADS-ADVANCE" else None
		)

		self.assertEqual(
			OptimaPayrollEntry.get_employee_advances(payroll, "deductions", ROWS), {"ADS-ADVANCE": "EAD-1"}
		)
