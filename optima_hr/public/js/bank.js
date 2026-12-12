// Bank Salary Slip Mapping: which Bank Salary Register field goes into which column of the bank's salary file.
const BANK_SALARY_FIELDS = [
	"salary_slip_id",
	"employee_id_name",
	"employee_name",
	"bank_ac_no",
	"iban",
	"passport_number",
	"net_pay",
	"base_salary",
	"house_allowance",
	"other_earnings",
	"total_deduction",
	"beneficiary_narration",
	"start_date",
	"end_date",
];

frappe.ui.form.on("Bank", {
	refresh(frm) {
		frm.fields_dict.bank_salary_slip_mapping?.grid.update_docfield_property(
			"field_in_salary_slip",
			"options",
			["", ...BANK_SALARY_FIELDS]
		);
	},
});
