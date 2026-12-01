import frappe
from frappe import _
from frappe.utils import cint, flt, get_datetime, now_datetime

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
	"shift",
	"project",
	"project_name",
	"activity",
	"quantity",
	"uom",
	"equipment_unit",
	"employee_name",
	"docstatus",
	"owner",
	"creation",
]


@frappe.whitelist(methods=["POST"])
def submit():
	"""Create (and by default submit) a Site Work Update in one call.

	Multipart form: `data` = JSON payload, `photo_0`, `photo_1`, ... = image files.
	Optional `photo_meta` inside the payload: list of {caption, taken_at, latitude, longitude}
	in the same order as the files. Safe to retry: `client_ref` makes the call idempotent.
	"""
	require_login()
	data = parse_payload()
	client_ref = (data.get("client_ref") or "").strip()
	if not client_ref:
		frappe.throw(_("client_ref is required."))

	existing = frappe.db.get_value(
		"Site Work Update", {"mobile_client_ref": client_ref}, ["name", "owner", "docstatus"], as_dict=True
	)
	if existing:
		if existing.owner != frappe.session.user:
			frappe.throw(_("Duplicate reference."))
		return {"name": existing.name, "docstatus": existing.docstatus, "duplicate": True}

	settings = get_settings()
	employee = get_employee()
	company = get_company(employee)
	check_project(data.get("project"), company)
	check_equipment(data.get("equipment_unit"), company)

	files = get_uploaded_files("photo_")
	max_photos = cint(settings.max_photos) or 6
	if len(files) > max_photos:
		frappe.throw(_("You can attach at most {0} photos.").format(max_photos))
	if cint(settings.require_work_photo) and not files:
		frappe.throw(_("Please add at least one site photo."))

	doc = frappe.get_doc(
		{
			"doctype": "Site Work Update",
			"company": company,
			"posting_date": data.get("posting_date"),
			"shift": data.get("shift") or "Day",
			"project": data.get("project"),
			"employee": employee.name if employee else None,
			"site_location": data.get("site_location"),
			"equipment_unit": data.get("equipment_unit"),
			"latitude": flt(data.get("latitude")) or None,
			"longitude": flt(data.get("longitude")) or None,
			"activity": data.get("activity"),
			"quantity": flt(data.get("quantity")),
			"uom": data.get("uom") or "Meter",
			"pipe_size": data.get("pipe_size"),
			"soil_type": data.get("soil_type"),
			"start_hour_meter": flt(data.get("start_hour_meter")),
			"end_hour_meter": flt(data.get("end_hour_meter")),
			"diesel_litres": flt(data.get("diesel_litres")),
			"manpower": cint(data.get("manpower")),
			"work_done": data.get("work_done"),
			"hindrances": data.get("hindrances"),
			"source": "Mobile App",
			"mobile_client_ref": client_ref,
		}
	)
	doc.insert()

	meta = data.get("photo_meta") or []
	for idx, (_field, storage) in enumerate(files):
		info = meta[idx] if idx < len(meta) and isinstance(meta[idx], dict) else {}
		file_doc = save_file(storage, doc.doctype, doc.name)
		doc.append(
			"photos",
			{
				"image": file_doc.file_url,
				"caption": info.get("caption"),
				"taken_at": get_datetime(info.get("taken_at")) if info.get("taken_at") else now_datetime(),
				"latitude": flt(info.get("latitude")) or None,
				"longitude": flt(info.get("longitude")) or None,
			},
		)
	if files:
		doc.save()

	if cint(settings.auto_submit_work_updates):
		doc.submit()

	return {"name": doc.name, "docstatus": doc.docstatus, "duplicate": False}


@frappe.whitelist(methods=["GET"])
def get_list(start=0, page_length=20, project=None, mine=1, from_date=None, to_date=None):
	"""Work updates the user can see. Managers can pass mine=0 to see everyone's."""
	require_login()
	start, page_length = paginate(start, page_length)
	filters = {"docstatus": ["<", 2]}
	if cint(mine):
		filters["owner"] = frappe.session.user
	if project:
		filters["project"] = project
	if from_date and to_date:
		filters["posting_date"] = ["between", [from_date, to_date]]
	elif from_date:
		filters["posting_date"] = [">=", from_date]
	return frappe.get_list(
		"Site Work Update",
		filters=filters,
		fields=LIST_FIELDS,
		order_by="posting_date desc, creation desc",
		limit_start=start,
		limit_page_length=page_length,
	)


@frappe.whitelist(methods=["GET"])
def get(name):
	require_login()
	doc = frappe.get_doc("Site Work Update", name)
	doc.check_permission("read")
	out = doc.as_dict(no_default_fields=False)
	out["photos"] = [{"image": p.image, "caption": p.caption, "taken_at": p.taken_at} for p in doc.photos]
	return out


@frappe.whitelist(methods=["GET"])
def project_summary(project):
	"""Totals per activity for a project, for the supervisor's progress screen."""
	require_login()
	frappe.has_permission("Site Work Update", "read", throw=True)
	rows = frappe.get_list(
		"Site Work Update",
		filters={"project": project, "docstatus": 1},
		fields=["activity", "uom", "quantity", "machine_hours", "diesel_litres", "posting_date"],
		limit_page_length=0,
	)
	totals = {}
	for r in rows:
		t = totals.setdefault(
			(r.activity, r.uom),
			frappe._dict(
				activity=r.activity,
				uom=r.uom,
				quantity=0,
				machine_hours=0,
				diesel_litres=0,
				updates=0,
				last_date=None,
			),
		)
		t.quantity += flt(r.quantity)
		t.machine_hours += flt(r.machine_hours)
		t.diesel_litres += flt(r.diesel_litres)
		t.updates += 1
		if not t.last_date or r.posting_date > t.last_date:
			t.last_date = r.posting_date
	return sorted(totals.values(), key=lambda t: (t.activity or "", t.uom or ""))
