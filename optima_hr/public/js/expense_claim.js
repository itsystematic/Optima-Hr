
frappe.ui.form.on("Expense Claim", {
    refresh(frm){
		frm.set_query("purchase_invoice", "expenses", function(doc,cdt ,cdn) {
            let current_row = locals[cdt][cdn];
			return {
				filters: {
					is_return: 0,
					docstatus: 1,
					status: ["in" , ["Partly Paid" , "Unpaid" ,"Overdue" ,"Submitted"]],
                    credit_to : current_row.default_account
				}
			};
		});

    },
	onload(frm){
		frm.trigger("get_expense_approver");
	},
    employee(frm){
		frm.trigger("get_expense_approver");
	},
	get_expense_approver(frm){
		if(frm.doc.employee){
			frappe.call({
				method: "frappe.client.get",
				args: {
					doctype: "Employee",
					name: frm.doc.employee,
				},
				callback: function(r) {
					if (r.message) {
						frm.set_value("expense_approver", r.message.expense_approver);
					}
				}
			})
		}
		else{
			if (!frm.doc.employee){
				frm.set_value("expense_approver", null);
			}
		}
	} ,

	calculate_total_advance_amount(frm) {
		frm.set_value("total_advance_amount", 0.00);
	}
})

frappe.ui.form.on("Expense Claim Detail", {
    async amount(frm, cdt, cdn){
        let current_row = locals[cdt][cdn];
        if (frm.doc.amount && frm.doc.purchase_invoice){
            await frm.call({
                method : "optima_payment.doc_events.expense_claim.validate_outstanding_amount" ,
                args : {
                    purchase_invoice : current_row.purchase_invoice ,
                    amount : amount.purchase_invoice
                },
            })
        }

        cur_frm.events.calculate_total_advance_amount(frm);
    },
    purchase_invoice(frm, cdt, cdn){
        let row = locals[cdt][cdn];
        frappe.db.get_value('Purchase Invoice' , row.purchase_invoice , ['outstanding_amount', 'cost_center', 'posting_date', 'remarks'])
            .then(r => {
				frappe.model.set_value(row, {
					"amount" : r.message.outstanding_amount ,
					"sanctioned_amount" : r.message.outstanding_amount,
					"cost_center" : r.message.cost_center,
					"expense_date" : r.message.posting_date,
					"description" : r.message.remarks
				});
                refresh_field("expenses");
            })
    },

	expenses_remove(frm, cdt, cdn){

		cur_frm.events.calculate_total(frm);
		cur_frm.events.calculate_total_advance_amount(frm);
		cur_frm.events.calculate_grand_total(frm);
		cur_frm.events.update_employee_advance_claimed_amount(frm) ;
	}

});
// Off Original Event and Make New Event 
frappe.ui.form.off("Expense Claim Advance" , "employee_advance");

frappe.ui.form.on("Expense Claim Advance", {
	employee_advance: function (frm, cdt, cdn) {
        
		var child = locals[cdt][cdn];
		if (!frm.doc.employee) {
			frappe.msgprint(__("Select an employee to get the employee advance."));
			frm.doc.advances = [];
			refresh_field("advances");
		} else {
			return frappe.call({
				method: "hrms.hr.doctype.expense_claim.expense_claim.get_advances",
				// HRMS v16 takes the whole claim and returns ready advance rows
				args: {
					expense_claim: frm.doc,
					advance_id: child.employee_advance,
				},
				callback: function (r) {
					let total_advance_amount = (frm.doc.advances || [])
						.filter((d) => d.name !== child.name)
						.map((d) => flt(d.allocated_amount))
						.reduce((a, b) => a + b, 0);
					let total_outstanding_amount = flt(frm.doc.grand_total) - total_advance_amount;
					if (r.message && r.message.length > 0) {
						let row = r.message[0];
						let unclaimed_amount = flt(row.unclaimed_amount);

						child.employee_advance = row.employee_advance;
						child.posting_date = row.posting_date;
						child.advance_account = row.advance_account;
						child.advance_paid = row.advance_paid;
						child.unclaimed_amount = unclaimed_amount;
						child.return_amount = flt(row.return_amount);
						child.exchange_rate = row.exchange_rate;
						child.reference_type = row.reference_type;
						child.reference_name = row.reference_name;
						// Optima rule: allocate no more than what is still outstanding on the claim
						child.allocated_amount =
							unclaimed_amount >= total_outstanding_amount ? total_outstanding_amount : unclaimed_amount;
						frm.trigger("calculate_grand_total");
						refresh_field("advances");
					}
				},
			});
		}
	},

});
