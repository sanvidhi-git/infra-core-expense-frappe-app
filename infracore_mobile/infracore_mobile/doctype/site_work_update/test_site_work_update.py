# Copyright (c) 2026, Sanvidhi and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate


class TestSiteWorkUpdate(IntegrationTestCase):
	def make(self, **kw):
		company = frappe.db.get_value("Company", {}, "name")
		project = frappe.db.get_value("Project", {"company": company}, "name")
		if not project:
			self.skipTest("Needs a Project in the test site")
		doc = frappe.get_doc(
			{
				"doctype": "Site Work Update",
				"company": company,
				"project": project,
				"posting_date": nowdate(),
				"activity": "Pilot Drilling",
				"quantity": 42,
			}
		)
		doc.update(kw)
		return doc

	def test_machine_hours(self):
		doc = self.make(start_hour_meter=100, end_hour_meter=108.5)
		doc.insert()
		self.assertEqual(doc.machine_hours, 8.5)

	def test_end_before_start_fails(self):
		doc = self.make(start_hour_meter=100, end_hour_meter=90)
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_future_date_fails(self):
		doc = self.make(posting_date=add_days(nowdate(), 2))
		self.assertRaises(frappe.ValidationError, doc.insert)
