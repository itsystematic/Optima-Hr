# Copyright (c) 2026, IT Systematic Company and Contributors
# See license.txt
"""Employee "Identification Document Type" link follows HRMS's rename to Employee Document Type."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from frappe.tests import UnitTestCase

from optima_hr import install
from optima_hr.install import (
	NEW_ID_DOCUMENT_DOCTYPE,
	OLD_ID_DOCUMENT_DOCTYPE,
	get_custom_fields,
	get_id_document_doctype,
	get_id_document_type_field,
	sync_id_document_type_field,
)

HAS_NUMBER_FILTER = json.dumps([[NEW_ID_DOCUMENT_DOCTYPE, "has_number", "=", 1]])


def doctypes_on_site(*names):
	"""frappe.db.exists stand-in: only DocTypes in `names` exist."""
	return lambda doctype, name=None, *args, **kwargs: doctype == "DocType" and name in names


class TestIdDocumentType(UnitTestCase):
	def test_resolver_returns_new_name_when_it_exists(self):
		with patch.object(install.frappe.db, "exists", side_effect=doctypes_on_site(NEW_ID_DOCUMENT_DOCTYPE)):
			self.assertEqual(get_id_document_doctype(), NEW_ID_DOCUMENT_DOCTYPE)

	def test_resolver_returns_old_name_otherwise(self):
		with patch.object(install.frappe.db, "exists", side_effect=doctypes_on_site(OLD_ID_DOCUMENT_DOCTYPE)):
			self.assertEqual(get_id_document_doctype(), OLD_ID_DOCUMENT_DOCTYPE)

	def test_field_on_new_hrms_links_new_doctype_with_has_number_filter(self):
		with patch.object(install.frappe.db, "exists", side_effect=doctypes_on_site(NEW_ID_DOCUMENT_DOCTYPE)):
			field = get_id_document_type_field()
			employee_fields = get_custom_fields()["Employee"]
		self.assertEqual(field["options"], NEW_ID_DOCUMENT_DOCTYPE)
		self.assertEqual(field["link_filters"], HAS_NUMBER_FILTER)
		self.assertIn(field, employee_fields)

	def test_field_on_old_hrms_keeps_old_doctype_without_filter(self):
		with patch.object(install.frappe.db, "exists", side_effect=doctypes_on_site(OLD_ID_DOCUMENT_DOCTYPE)):
			field = get_id_document_type_field()
		self.assertEqual(field["options"], OLD_ID_DOCUMENT_DOCTYPE)
		self.assertNotIn("link_filters", field)

	def _sync(self, custom_field, *doctypes):
		with (
			patch.object(install.frappe.db, "get_value", return_value="Employee-identification_document_type"),
			patch.object(install.frappe.db, "exists", side_effect=doctypes_on_site(*doctypes)),
			patch.object(install.frappe, "get_doc", return_value=custom_field),
		):
			sync_id_document_type_field()

	def _custom_field(self, options, link_filters=None):
		return SimpleNamespace(options=options, link_filters=link_filters, save=MagicMock())

	def test_sync_repairs_link_to_missing_old_doctype(self):
		custom_field = self._custom_field(OLD_ID_DOCUMENT_DOCTYPE)
		self._sync(custom_field, NEW_ID_DOCUMENT_DOCTYPE)
		self.assertEqual(custom_field.options, NEW_ID_DOCUMENT_DOCTYPE)
		self.assertEqual(custom_field.link_filters, HAS_NUMBER_FILTER)
		custom_field.save.assert_called_once()

	def test_sync_adds_filter_after_hrms_rename(self):
		# HRMS's rename patch already moved the options; only the filter is missing.
		custom_field = self._custom_field(NEW_ID_DOCUMENT_DOCTYPE)
		self._sync(custom_field, NEW_ID_DOCUMENT_DOCTYPE)
		self.assertEqual(custom_field.options, NEW_ID_DOCUMENT_DOCTYPE)
		self.assertEqual(custom_field.link_filters, HAS_NUMBER_FILTER)
		custom_field.save.assert_called_once()

	def test_sync_never_writes_old_name_back(self):
		custom_field = self._custom_field(NEW_ID_DOCUMENT_DOCTYPE, HAS_NUMBER_FILTER)
		self._sync(custom_field, NEW_ID_DOCUMENT_DOCTYPE)
		self.assertEqual(custom_field.options, NEW_ID_DOCUMENT_DOCTYPE)
		custom_field.save.assert_not_called()

	def test_sync_leaves_old_hrms_untouched(self):
		custom_field = self._custom_field(OLD_ID_DOCUMENT_DOCTYPE)
		self._sync(custom_field, OLD_ID_DOCUMENT_DOCTYPE)
		self.assertEqual(custom_field.options, OLD_ID_DOCUMENT_DOCTYPE)
		self.assertIsNone(custom_field.link_filters)
		custom_field.save.assert_not_called()

	def test_sync_keeps_custom_link_filters(self):
		custom_filter = json.dumps([[NEW_ID_DOCUMENT_DOCTYPE, "has_expiry", "=", 1]])
		custom_field = self._custom_field(NEW_ID_DOCUMENT_DOCTYPE, custom_filter)
		self._sync(custom_field, NEW_ID_DOCUMENT_DOCTYPE)
		self.assertEqual(custom_field.link_filters, custom_filter)
		custom_field.save.assert_not_called()

	def test_sync_does_nothing_without_the_field(self):
		with (
			patch.object(install.frappe.db, "get_value", return_value=None),
			patch.object(install.frappe, "get_doc") as get_doc,
		):
			sync_id_document_type_field()
		get_doc.assert_not_called()
