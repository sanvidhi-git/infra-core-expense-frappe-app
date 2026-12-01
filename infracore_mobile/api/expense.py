import html

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

from infracore_mobile.api.common import (
	check_equipment,
	check_project,
	get_company,
	get_employee,
	get_settings,
	get_uploaded_files,
	paginate,
	parse_payload,
	require_login,
	save_file,
)

LIST_FIELDS = [
	"name",
	"posting_date",
	"employee_name",
	"project",
	"total_claimed_amount",
	"total_sanctioned_amount",
	"approval_status",
	"status",
	"docstatus",
	"creation",
]


def _expense_approver(employee):
	if employee.expense_approver:
		return employee.expense_approver
	if employee.department:
		return frappe.db.get_value(
			"Department Approver",
			{"parent": employee.department, "parentfield": "expense_approvers"},
			"approver",
			order_by="idx asc",
		)
	return None


def _cost_center(company, equipment_unit=None, project=None):
	cc = None
	if equipment_unit:
		cc = frappe.db.get_value("Equipment Unit", equipment_unit, "default_cost_center")
	if not cc and project:
		cc = frappe.db.get_value("Project", project, "cost_center")
	return cc or frappe.get_cached_value("Company", company, "cost_center")


@frappe.whitelist(methods=["POST"])
def submit():
	"""Create a draft Expense Claim for the logged-in employee, with receipt photos.

	Multipart form: `data` = JSON payload {client_ref, project, equipment_unit, remark,
	expenses: [{expense_date, expense_type, amount, description}]}, and files named
	`receipt_<row index>_<n>` (row index starts at 0). The claim stays in Draft so the
	expense approver can approve it in ERPNext or in the app.
	"""
	require_login()
	data = parse_payload()
	client_ref = (data.get("client_ref") or "").strip()
	if not client_ref:
		frappe.throw(_("client_ref is required."))

	existing = frappe.db.get_value(
		"Expense Claim", {"infracore_client_ref": client_ref}, ["name", "owner", "docstatus"], as_dict=True
	)
	if existing:
		if existing.owner != frappe.session.user:
			frappe.throw(_("Duplicate reference."))
		return {"name": existing.name, "docstatus": existing.docstatus, "duplicate": True}

	employee = get_employee(required=True)
	company = get_company(employee)
	project = data.get("project")
	equipment_unit = data.get("equipment_unit")
	check_project(project, company)
	check_equipment(equipment_unit, company)

	rows = data.get("expenses") or []
	if not rows:
		frappe.throw(_("Add at least one expense line."))

	allowed_types = set(
		frappe.get_all(
			"Expense Claim Account",
			filters={"parenttype": "Expense Claim Type", "company": company},
			pluck="parent",
		)
	)
	files = get_uploaded_files("receipt_")
	files_by_row = {}
	for field, storage in files:
		parts = field.split("_")
		row_idx = cint(parts[1]) if len(parts) > 1 else 0
		files_by_row.setdefault(row_idx, []).append(storage)

	settings = get_settings()
	cost_center = _cost_center(company, equipment_unit, project)
	expenses = []
	for idx, row in enumerate(rows):
		amount = flt(row.get("amount"))
		if amount <= 0:
			frappe.throw(_("Line {0}: amount must be more than zero.").format(idx + 1))
		if row.get("expense_type") not in allowed_types:
			frappe.throw(
				_("Line {0}: expense type {1} is not set up for {2}.").format(
					idx + 1, row.get("expense_type"), company
				)
			)
		expense_date = getdate(row.get("expense_date") or nowdate())
		if expense_date > getdate(nowdate()):
			frappe.throw(_("Line {0}: date cannot be in the future.").format(idx + 1))
		if cint(settings.require_receipt_photo) and not files_by_row.get(idx):
			frappe.throw(_("Line {0}: please attach a receipt photo.").format(idx + 1))
		expenses.append(
			{
				"expense_date": expense_date,
				"expense_type": row.get("expense_type"),
				"description": html.escape(row.get("description") or ""),
				"amount": amount,
				"sanctioned_amount": amount,
				"project": project,
				"equipment_unit": equipment_unit,
				"cost_center": cost_center,
			}
		)

	doc = frappe.get_doc(
		{
			"doctype": "Expense Claim",
			"employee": employee.name,
			"company": company,
			"posting_date": nowdate(),
			"expense_approver": _expense_approver(employee),
			"approval_status": "Draft",
			"project": project,
			"equipment_unit": equipment_unit,
			"cost_center": cost_center,
			"remark": data.get("remark"),
			"expenses": expenses,
			"infracore_client_ref": client_ref,
			"infracore_source": "Mobile App",
		}
	)
	# Ownership is enforced above (employee is always the caller's own record), so the
	# claim can be created even where the Employee role has no direct create rights.
	doc.insert(ignore_permissions=True)

	receipts = []
	for row_idx in sorted(files_by_row):
		for n, storage in enumerate(files_by_row[row_idx]):
			file_doc = save_file(
				storage, doc.doctype, doc.name, filename_prefix=f"line{row_idx + 1}-{n + 1}-"
			)
			receipts.append((row_idx, file_doc.file_url))

	if receipts:
		for row_idx, url in receipts:
			if row_idx < len(doc.expenses):
				row = doc.expenses[row_idx]
				link = f'<p><a href="{html.escape(url)}" target="_blank">Receipt</a></p>'
				row.description = (row.description or "") + link
		doc.save(ignore_permissions=True)

	return {"name": doc.name, "docstatus": doc.docstatus, "duplicate": False, "receipts": len(receipts)}


@frappe.whitelist(methods=["GET"])
def get_list(start=0, page_length=20):
	"""The caller's own expense claims."""
	require_login()
	start, page_length = paginate(start, page_length)
	employee = get_employee()
	if not employee:
		return []
	return frappe.get_all(
		"Expense Claim",
		filters={"employee": employee.name},
		fields=LIST_FIELDS,
		order_by="creation desc",
		limit_start=start,
		limit_page_length=page_length,
	)


def _can_view(doc):
	employee = get_employee()
	if employee and doc.employee == employee.name:
		return True
	if doc.expense_approver == frappe.session.user:
		return True
	return frappe.has_permission("Expense Claim", "read", doc=doc)


@frappe.whitelist(methods=["GET"])
def get(name):
	require_login()
	doc = frappe.get_doc("Expense Claim", name)
	if not _can_view(doc):
		raise frappe.PermissionError
	attachments = frappe.get_all(
		"File",
		filters={"attached_to_doctype": "Expense Claim", "attached_to_name": name},
		fields=["file_name", "file_url"],
		order_by="creation asc",
	)
	return {
		"name": doc.name,
		"employee": doc.employee,
		"employee_name": doc.employee_name,
		"posting_date": doc.posting_date,
		"project": doc.project,
		"equipment_unit": doc.equipment_unit,
		"remark": doc.remark,
		"approval_status": doc.approval_status,
		"status": doc.status,
		"docstatus": doc.docstatus,
		"expense_approver": doc.expense_approver,
		"total_claimed_amount": doc.total_claimed_amount,
		"total_sanctioned_amount": doc.total_sanctioned_amount,
		"expenses": [
			{
				"idx": r.idx,
				"expense_date": r.expense_date,
				"expense_type": r.expense_type,
				"description": frappe.utils.strip_html(r.description or "").strip(),
				"amount": r.amount,
				"sanctioned_amount": r.sanctioned_amount,
			}
			for r in doc.expenses
		],
		"attachments": attachments,
		"can_approve": doc.docstatus == 0 and doc.expense_approver == frappe.session.user,
	}


@frappe.whitelist(methods=["GET"])
def pending_approvals(start=0, page_length=50):
	"""Draft claims waiting for the caller as expense approver."""
	require_login()
	start, page_length = paginate(start, page_length, default=50)
	return frappe.get_all(
		"Expense Claim",
		filters={"expense_approver": frappe.session.user, "docstatus": 0, "approval_status": "Draft"},
		fields=LIST_FIELDS,
		order_by="posting_date asc",
		limit_start=start,
		limit_page_length=page_length,
	)


@frappe.whitelist(methods=["POST"])
def act(name, action, sanctioned=None, remark=None):
	"""Approve or reject a claim as its expense approver, then submit it.

	`sanctioned` is an optional JSON map {row idx: sanctioned amount} for partial approval.
	Runs with the approver's own ERPNext permissions.
	"""
	require_login()
	if action not in ("Approve", "Reject"):
		frappe.throw(_("Action must be Approve or Reject."))
	doc = frappe.get_doc("Expense Claim", name)
	if doc.docstatus != 0:
		frappe.throw(_("This claim has already been processed."))
	if doc.expense_approver != frappe.session.user:
		frappe.throw(_("Only the expense approver of this claim can act on it."), frappe.PermissionError)

	if action == "Approve":
		amounts = frappe.parse_json(sanctioned) if sanctioned else {}
		for row in doc.expenses:
			key = str(row.idx)
			if key in amounts:
				value = flt(amounts[key])
				if value < 0 or value > flt(row.amount):
					frappe.throw(
						_("Row {0}: sanctioned amount must be between 0 and the claimed amount.").format(
							row.idx
						)
					)
				row.sanctioned_amount = value
		doc.approval_status = "Approved"
	else:
		doc.approval_status = "Rejected"

	if remark:
		doc.remark = ((doc.remark or "") + f"\n{action}d by {frappe.session.user}: {remark}").strip()
	doc.save()
	doc.submit()
	return {"name": doc.name, "approval_status": doc.approval_status, "status": doc.status}
