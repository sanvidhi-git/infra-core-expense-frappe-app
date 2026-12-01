// Copyright (c) 2026, Sanvidhi and contributors
// For license information, please see license.txt

frappe.ui.form.on("Site Work Update", {
	setup(frm) {
		frm.set_query("project", () => ({ filters: { company: frm.doc.company, status: "Open" } }));
		frm.set_query("equipment_unit", () => ({ filters: { company: frm.doc.company, disabled: 0 } }));
		frm.set_query("cost_center", () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
	},
	start_hour_meter(frm) {
		frm.trigger("calculate_machine_hours");
	},
	end_hour_meter(frm) {
		frm.trigger("calculate_machine_hours");
	},
	calculate_machine_hours(frm) {
		const start = flt(frm.doc.start_hour_meter);
		const end = flt(frm.doc.end_hour_meter);
		frm.set_value("machine_hours", start && end && end >= start ? flt(end - start, 2) : 0);
	},
});
