// Copyright (c) 2026, IT Systematic Company and contributors
// For license information, please see license.txt

// No calculation here: HRMS pays the approved hours through the Overtime Slip.
frappe.ui.form.on("Overtime Request", {
	refresh(frm) {
		if (frm.doc.attendance) {
			frm.add_custom_button(__("Attendance"), () => frappe.set_route("Form", "Attendance", frm.doc.attendance), __("View"));
		}
		if (frm.doc.overtime_slip) {
			frm.add_custom_button(__("Overtime Slip"), () => frappe.set_route("Form", "Overtime Slip", frm.doc.overtime_slip), __("View"));
		}
		if (frm.doc.is_system_generated) {
			frm.set_intro(__("Created by the system from the attendance overtime."), "blue");
		}
	},

	requested_hours(frm) {
		// approved hours follow the request until the HR Manager step
		if (frm.doc.workflow_state !== "Pending HR Approval") {
			frm.set_value("approved_hours", frm.doc.requested_hours);
		}
	},
});
