# Copyright (c) 2026, Sanvidhi and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, nowdate


class SiteWorkUpdate(Document):
	def validate(self):
		self.validate_dates()
		self.validate_company_links()
		self.set_cost_center()
		self.set_machine_hours()

	def before_submit(self):
		settings = frappe.get_cached_doc("Infracore Mobile Settings")
		if cint(settings.require_work_photo) and not self.photos:
			frappe.throw(_("Please add at least one site photo before submitting."))

	def validate_dates(self):
		if getdate(self.posting_date) > getdate(nowdate()):
			frappe.throw(_("Date cannot be in the future."))

	def validate_company_links(self):
		project_company = frappe.db.get_value("Project", self.project, "company")
		if project_company and project_company != self.company:
			frappe.throw(
				_("Project {0} belongs to {1}, not {2}.").format(self.project, project_company, self.company)
			)
		if self.equipment_unit:
			eq_company = frappe.db.get_value("Equipment Unit", self.equipment_unit, "company")
			if eq_company and eq_company != self.company:
				frappe.throw(
					_("Equipment {0} belongs to {1}, not {2}.").format(
						self.equipment_unit, eq_company, self.company
					)
				)

	def set_cost_center(self):
		if not self.cost_center and self.equipment_unit:
			self.cost_center = frappe.db.get_value(
				"Equipment Unit", self.equipment_unit, "default_cost_center"
			)
		if not self.cost_center:
			self.cost_center = frappe.db.get_value("Project", self.project, "cost_center")

	def set_machine_hours(self):
		start, end = flt(self.start_hour_meter), flt(self.end_hour_meter)
		if start and end:
			if end < start:
				frappe.throw(_("End hour meter reading cannot be less than the start reading."))
			self.machine_hours = flt(end - start, 2)
		else:
			self.machine_hours = 0
