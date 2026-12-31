import frappe
from frappe.tests.utils import FrappeTestCase

from optima_hr.patches.v15_0.copy_salary_component_fields import get_values_to_copy

FIELDS = {"custom_percent": "percent", "custom_absent": "absent", "custom_ssa_name": "ssa_name"}


class TestCopySalaryComponentFields(FrappeTestCase):
	def test_only_empty_new_fields_are_filled(self):
		"""Is an old value copied, unless the new field already has one?"""
		component = frappe._dict(
			custom_percent=1.5, percent=0, custom_absent=1, absent=None, custom_ssa_name="old", ssa_name="new"
		)

		self.assertEqual(get_values_to_copy(component, FIELDS), {"percent": 1.5, "absent": 1})

	def test_second_run_changes_nothing(self):
		"""Is it safe to run the copy twice?"""
		component = frappe._dict(
			custom_percent=1.5, percent=0, custom_absent=1, absent=0, custom_ssa_name="base", ssa_name=""
		)
		component.update(get_values_to_copy(component, FIELDS))

		self.assertEqual(get_values_to_copy(component, FIELDS), {})
