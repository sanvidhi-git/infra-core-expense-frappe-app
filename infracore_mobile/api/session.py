import frappe
import frappe.sessions
from frappe.utils import cint, now_datetime

import infracore_mobile
from infracore_mobile.api.common import (
	allowed_projects,
	get_company,
	get_employee,
	get_settings,
	is_manager,
	require_login,
)


@frappe.whitelist(methods=["GET"])
def ping():
	"""Cheap call the app uses to check that the session is still valid."""
	require_login()
	return {
		"user": frappe.session.user,
		"server_time": str(now_datetime()),
		"backend_version": infracore_mobile.__version__,
	}


@frappe.whitelist(methods=["GET"])
def bootstrap():
	"""Everything the app needs after login: who the user is, and the masters for the forms."""
	require_login()
	user = frappe.session.user
	employee = get_employee(user)
	company = get_company(employee)
	settings = get_settings()
	roles = frappe.get_roles(user)

	equipment = frappe.get_all(
		"Equipment Unit",
		filters={"company": company, "disabled": 0},
		fields=["name", "equipment_name", "equipment_type", "default_cost_center"],
		order_by="equipment_type, equipment_name",
	)
	expense_types = frappe.get_all(
		"Expense Claim Account",
		filters={"parenttype": "Expense Claim Type", "company": company},
		pluck="parent",
		order_by="parent",
	)
	activities = (frappe.get_meta("Site Work Update").get_field("activity").options or "").split("\n")

	return {
		"user": user,
		"full_name": frappe.utils.get_fullname(user),
		"user_image": frappe.db.get_value("User", user, "user_image"),
		"roles": roles,
		"employee": employee,
		"company": company,
		"currency": frappe.get_cached_value("Company", company, "default_currency"),
		"is_manager": is_manager(user),
		"can_approve_expenses": "Expense Approver" in roles or "HR Manager" in roles,
		"projects": allowed_projects(company, user),
		"equipment": equipment,
		"expense_types": sorted(set(expense_types)),
		"activities": [a for a in activities if a],
		"uoms": ["Meter", "Nos", "Litre"],
		"settings": {
			"require_work_photo": cint(settings.require_work_photo),
			"require_receipt_photo": cint(settings.require_receipt_photo),
			"max_photos": cint(settings.max_photos) or 6,
			"min_app_version": settings.min_app_version,
			"apk_download_url": settings.apk_download_url,
		},
		"backend_version": infracore_mobile.__version__,
		"server_time": str(now_datetime()),
		# The app sends this back as X-Frappe-CSRF-Token on every POST.
		"csrf_token": frappe.sessions.get_csrf_token(),
	}
