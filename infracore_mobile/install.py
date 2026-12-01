from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

CUSTOM_FIELDS = {
	"Expense Claim": [
		{
			"fieldname": "infracore_client_ref",
			"label": "Mobile Client Reference",
			"fieldtype": "Data",
			"insert_after": "remark",
			"read_only": 1,
			"hidden": 1,
			"no_copy": 1,
			"search_index": 1,
			"description": "Unique id sent by the Infracore mobile app so that retries never create duplicates.",
		},
		{
			"fieldname": "infracore_source",
			"label": "Source",
			"fieldtype": "Select",
			"options": "\nDesk\nMobile App",
			"insert_after": "infracore_client_ref",
			"read_only": 1,
			"no_copy": 1,
		},
	],
}


def after_install():
	make_custom_fields()


def after_migrate():
	make_custom_fields()


def make_custom_fields():
	create_custom_fields(CUSTOM_FIELDS, ignore_validate=True, update=True)
