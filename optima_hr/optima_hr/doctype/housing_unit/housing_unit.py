# Copyright (c) 2026, IT Systematic Company and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class HousingUnit(Document):
	def validate(self):
		# read-only on the form: the number of occupants in the table
		self.occupied = len(self.occupants)
