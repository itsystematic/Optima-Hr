import re

import frappe
from frappe.tests.utils import FrappeTestCase


class TestGratuityCalculatorForm(FrappeTestCase):
	def test_form_calls_whitelisted_optima_hr_methods(self):
		"""Do the Pay button and the employee lookup work on a site without hr_ksa?"""
		path = frappe.get_app_path(
			"optima_hr", "optima_hr", "doctype", "gratuity_calculator", "gratuity_calculator.js"
		)
		with open(path) as form:
			methods = re.findall(r"""method\s*:\s*["'](\w+(?:\.\w+)+)["']""", form.read())

		self.assertEqual(len(methods), 2)
		for method in methods:
			with self.subTest(method=method):
				self.assertTrue(method.startswith("optima_hr."))
				self.assertIn(frappe.get_attr(method), frappe.whitelisted)
