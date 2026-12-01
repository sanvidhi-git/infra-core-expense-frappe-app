import json
import os

import frappe
from frappe import _
from frappe.utils import cint

MAX_FILE_BYTES = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".pdf"}
MANAGER_ROLES = {"System Manager", "Projects Manager", "Infracore Project Manager", "Infracore Director"}


def require_login():
	if frappe.session.user == "Guest":
		raise frappe.AuthenticationError(_("Please log in."))


def get_settings():
	return frappe.get_cached_doc("Infracore Mobile Settings")


def get_employee(user=None, required=False):
	"""Return the active Employee linked to the user, as a dict, or None."""
	user = user or frappe.session.user
	emp = frappe.db.get_value(
		"Employee",
		{"user_id": user, "status": "Active"},
		["name", "employee_name", "company", "department", "designation", "expense_approver"],
		as_dict=True,
	)
	if required and not emp:
		frappe.throw(
			_(
				"Your login is not linked to an active Employee record. Ask HR to set the User ID on your Employee."
			),
			title=_("No Employee Record"),
		)
	return emp


def get_company(employee=None):
	if employee and employee.get("company"):
		return employee["company"]
	company = get_settings().default_company or frappe.defaults.get_user_default("Company")
	if not company:
		frappe.throw(_("No company found. Set a Default Company in Infracore Mobile Settings."))
	return company


def parse_payload():
	"""Read the JSON payload sent either as a multipart field `data` or as a JSON body."""
	raw = frappe.form_dict.get("data")
	if raw is None:
		return frappe._dict(frappe.form_dict)
	if isinstance(raw, str):
		raw = json.loads(raw)
	return frappe._dict(raw)


def get_uploaded_files(prefix):
	"""Return [(field_name, FileStorage)] for multipart files whose field name starts with prefix."""
	request = getattr(frappe.local, "request", None)
	if not request or not request.files:
		return []
	out = []
	for key in sorted(request.files.keys()):
		if key.startswith(prefix):
			for storage in request.files.getlist(key):
				out.append((key, storage))
	return out


def save_file(storage, doctype, docname, filename_prefix=""):
	"""Save an uploaded file as a private File attached to the given document. Returns the File doc."""
	filename = os.path.basename(storage.filename or "photo.jpg")
	ext = os.path.splitext(filename)[1].lower()
	if ext not in ALLOWED_EXTENSIONS:
		frappe.throw(_("File type {0} is not allowed. Send a photo or a PDF.").format(ext or "?"))
	content = storage.stream.read()
	if not content:
		frappe.throw(_("Uploaded file {0} is empty.").format(filename))
	if len(content) > MAX_FILE_BYTES:
		frappe.throw(_("File {0} is larger than 10 MB.").format(filename))
	file_doc = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": f"{filename_prefix}{filename}",
			"attached_to_doctype": doctype,
			"attached_to_name": docname,
			"is_private": 1,
			"content": content,
		}
	)
	file_doc.save(ignore_permissions=True)
	return file_doc


def is_manager(user=None):
	return bool(MANAGER_ROLES.intersection(frappe.get_roles(user or frappe.session.user)))


def allowed_projects(company, user=None):
	"""Open projects of the company the user may report against."""
	user = user or frappe.session.user
	filters = {"company": company, "status": "Open"}
	if get_settings().project_scope == "Only projects where the user is a member" and not is_manager(user):
		member_of = frappe.get_all(
			"Project User", filters={"user": user, "parenttype": "Project"}, pluck="parent"
		)
		filters["name"] = ["in", member_of or [""]]
	return frappe.get_all(
		"Project",
		filters=filters,
		fields=["name", "project_name", "project_type", "cost_center", "expected_end_date"],
		order_by="modified desc",
		limit_page_length=500,
	)


def check_project(project, company, user=None):
	if not project:
		return
	if project not in {p.name for p in allowed_projects(company, user)}:
		frappe.throw(_("You cannot post against project {0}.").format(project))


def check_equipment(equipment_unit, company):
	if not equipment_unit:
		return
	eq = frappe.db.get_value("Equipment Unit", equipment_unit, ["company", "disabled"], as_dict=True)
	if not eq or eq.company != company or cint(eq.disabled):
		frappe.throw(_("Equipment {0} is not available for {1}.").format(equipment_unit, company))


def paginate(start, page_length, default=20, maximum=100):
	return max(cint(start), 0), min(max(cint(page_length) or default, 1), maximum)
