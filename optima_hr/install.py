import json

import frappe 
from frappe import _
from os import listdir
from click import secho
from frappe import get_app_path
from frappe.core.doctype.data_import.data_import import import_doc
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields



def after_app_install(app_name) :

    if not app_name == "optima_hr" :
        return 
    
    delete_genders()
    delete_conflicting_date_fields()
    add_standard_data()
    add_additional_fields()


def delete_genders():
    genders = frappe.get_all("Gender", pluck="name") 
    
    accepted = ['Male', 'Female']
    
    for gender in genders:
        if gender not in accepted:
            # Update all linked records to None before deleting
            for doctype in ['Customer', 'Employee', 'User', 'Lead', 'Contact']:
                try:
                    frappe.db.sql(f"""
                        UPDATE `tab{doctype}` 
                        SET gender = NULL 
                        WHERE gender = %s
                    """, (gender,))
                except Exception:
                    pass  # Table might not exist
            
            frappe.db.commit()
            frappe.delete_doc("Gender", gender, ignore_permissions=True, force=True)


def delete_conflicting_date_fields():
    """Delete custom fields that have Data fieldtype but need to be Date"""
    date_fields_to_delete = [
        ('Employee', 'issue_date'),
        ('Employee', 'expire_date'),
    ]
    
    for doctype, fieldname in date_fields_to_delete:
        try:
            existing_field = frappe.db.get_value('Custom Field', 
                {'dt': doctype, 'fieldname': fieldname}, 
                ['name', 'fieldtype'], as_dict=True)
            
            if existing_field and existing_field.fieldtype == 'Data':
                frappe.delete_doc('Custom Field', existing_field.name, 
                    ignore_permissions=True, force=True)
        except Exception:
            pass
    
    frappe.db.commit()


def add_standard_data() :
    all_files_in_folders = listdir(get_app_path("optima_hr", "files"))
    secho("Install Doctypes From Files  => {}".format(" , ".join(all_files_in_folders)), fg="blue")
    for file in all_files_in_folders:
        import_doc(get_app_path("optima_hr", "files/" + f"{file}"))



# HRMS v16 renamed "Identification Document Type" to "Employee Document Type"
# (patch hrms.patches.v16_0.rename_identification_document_type). Older HRMS v16 builds
# still ship the old name, so the Employee link follows whichever DocType the site has.
OLD_ID_DOCUMENT_DOCTYPE = "Identification Document Type"
NEW_ID_DOCUMENT_DOCTYPE = "Employee Document Type"
ID_DOCUMENT_TYPE_FIELD = "identification_document_type"


def get_id_document_doctype():
    """Return the HRMS DocType that holds identification document types on this site."""
    if frappe.db.exists("DocType", NEW_ID_DOCUMENT_DOCTYPE):
        return NEW_ID_DOCUMENT_DOCTYPE
    return OLD_ID_DOCUMENT_DOCTYPE


def get_id_document_link_filters(doctype):
    """Only types that carry a number, as HRMS does on Travel Request (personal_id_type).

    The old DocType has no `has_number` flag, so it gets no filter.
    """
    if doctype != NEW_ID_DOCUMENT_DOCTYPE:
        return None
    return json.dumps([[NEW_ID_DOCUMENT_DOCTYPE, "has_number", "=", 1]])


def get_id_document_type_field():
    doctype = get_id_document_doctype()
    field = {
        "fieldname": ID_DOCUMENT_TYPE_FIELD,
        "label": _("Identification Document Type"),
        "fieldtype": "Link",
        "options": doctype,
        "insert_after": "nationality",
    }
    link_filters = get_id_document_link_filters(doctype)
    if link_filters:
        field["link_filters"] = link_filters
    return field


def sync_id_document_type_field():
    """Keep the existing Employee custom field pointing at a DocType this site has.

    Idempotent; runs after every migrate. HRMS's rename patch already moves the link
    (frappe.rename_doc updates Custom Field options); this only repairs a link whose
    target DocType is gone, and adds the has_number filter when it is empty. Label and
    any other customisation stay as they are. Does nothing when the field is not on the site.
    """
    name = frappe.db.get_value("Custom Field", {"dt": "Employee", "fieldname": ID_DOCUMENT_TYPE_FIELD})
    if not name:
        return

    custom_field = frappe.get_doc("Custom Field", name)
    changed = False
    if not frappe.db.exists("DocType", custom_field.options):
        custom_field.options = get_id_document_doctype()
        changed = True

    link_filters = get_id_document_link_filters(custom_field.options)
    if link_filters and not custom_field.link_filters:
        custom_field.link_filters = link_filters
        changed = True

    if changed:
        custom_field.save(ignore_permissions=True)


def add_additional_fields():
    custom_fields = get_custom_fields()
    create_custom_fields(custom_fields , update=True)


# Overtime Slip rows paid through an approved Overtime Request (Optima HR Setting "Enable Overtime Request")
OVERTIME_DETAILS_FIELDS = [
    {
        "fieldname": "overtime_request",
        "fieldtype": "Link",
        "label": _("Overtime Request"),
        "options": "Overtime Request",
        "insert_after": "reference_document",
        "read_only": 1,
        "in_list_view": 1,
    },
    {
        "fieldname": "actual_hours",
        "fieldtype": "Float",
        "label": _("Actual Hours"),
        "insert_after": "overtime_request",
        "read_only": 1,
    },
    {
        "fieldname": "approved_hours",
        "fieldtype": "Float",
        "label": _("Approved Hours"),
        "insert_after": "actual_hours",
        "read_only": 1,
    },
]


def get_custom_fields():
    custom_fields = {
        "Shift Type" : [
            {
                "fieldname" : "section_break_40" ,
                "insert_after" : "early_exit_grace_period" ,
                "fieldtype" : "Section Break" ,
                "label" : _("Auto Attendance Settings"),
            },
            {
                "fieldname":"early_checkout",
                "fieldtype":"Table",
                "label":_("Early Checkout"),
                "options" :"Auto Attendance Settings",
                "insert_after" :"section_break_40"
            },
            {
                "fieldname" :"column_break_41" ,
                "insert_after" :"early_checkout",
                "fieldtype" :"Column Break"
            },
            {
                "fieldname":"late_checkin",
                "fieldtype":"Table",
                "label":_("Late Checkin"),
                "options" :"Auto Attendance Settings",
                "insert_after" :"column_break_41"
            },
            {
                "fieldname":"late_or_early_checkin",
                "fieldtype":"Table",
                "label":_("Late or Early Checkin"),
                "options" :"Auto Attendance Settings",
                "insert_after" :"late_checkin"
            },
        ],
        "Overtime Details": OVERTIME_DETAILS_FIELDS,
        "Employee": [
        {
            "fieldname": "is_vacationer",
            "fieldtype": "Check",
            "label": _("Is vacationer"),
            "insert_after": "date_of_joining",
        },
        {
            "fieldname": "identification_",
            "fieldtype": "Tab Break",
            "label": _("Identification"),
            "insert_after": "grade",
        },
        {
            "fieldname": "nationality",
            "fieldtype": "Link",
            "label": _("Nationality"),
            "options": "Nationality",
            "insert_after": "identification_",
        },
        get_id_document_type_field(),
        {
            "fieldname": "identification_document_number",
            "label": _("Identification Document Number"),
            "fieldtype": "Data",
            "insert_after": "identification_document_type",
            "depends_on": "eval:doc.identification_document_type",
            "mandatory_depends_on": "eval:doc.identification_document_type"
        },
        {
            "fieldname": "column_break_8t4r6",
            "fieldtype": "Column Break",
            "insert_after": "identification_document_number",
        },
        {
            "fieldname": "issue_date",
            "label": _("Issue Date"),
            "fieldtype": "Date",
            "insert_after": "column_break_8t4r6",
            "depends_on": "eval:doc.identification_document_type",
        },
        {
            "fieldname": "expire_date",
            "label": _("Expire Date"),
            "fieldtype": "Date",
            "insert_after": "issue_date",
            "depends_on": "eval:doc.identification_document_type",
            "mandatory_depends_on": "eval:doc.identification_document_type"
        },
        {
            "fieldname": "identification_place_of_issue",
            "label": _("Identification Place Of Issue"),
            "fieldtype": "Data",
            "insert_after": "expire_date",
            "depends_on": "eval:doc.identification_document_type",
            "translatable": 1,
        },
        {
            "fieldname": "is_saudi_arabia",
            "fieldtype": "Check",
            "label":_( "Is Saudi Arabia"),
            "insert_after": "identification_place_of_issue",
            "hidden": 1,
            "fetch_from": "nationality.is_saudi_arabia",
        },
        {
            "fieldname": "guarantor_data",
            "fieldtype": "Section Break",
            "label": _("Guarantor Data"),
            "insert_after": "is_saudi_arabia",
            "depends_on": "eval: doc.is_saudi_arabia == 0",
        },
        {
            "fieldname": "guarantor_name",
            "label": _("Guarantor Name"),
            "fieldtype": "Data",
            "insert_after": "guarantor_data",
            "translatable": 1,
        },
        {
            "fieldname": "guarantor_number",
            "fieldtype": "Data",
            "label": _("Guarantor Number"),
            "insert_after": "guarantor_name",
            "translatable": 1,
        },
        {
            "fieldname": "guarantor_email",
            "label": _("Guarantor Email"),
            "fieldtype": "Data",
            "insert_after": "guarantor_number",
            "translatable": 1,
        },
        {
            "fieldname": "column_break_t0t1j",
            "fieldtype": "Column Break",
            "insert_after": "guarantor_email",
        },
        {
            "fieldname": "guarantor_phone",
            "label": _("Guarantor Phone"),
            "fieldtype": "Data",
            "insert_after": "column_break_t0t1j",
            "translatable": 1,
            "options": "Phone",
        },
        {
            "fieldname": "guarantor_address",
            "label": _("Guarantor Address"),
            "fieldtype": "Data",
            "insert_after": "guarantor_phone",
            "translatable": 1,
        }
    ],
        "Attendance": [
            {
                "fieldname" : "is_vacation" ,
                "fieldtype" : "Check" ,
                "label" : _("Is vacation") ,
                "insert_after" : "employee",
                "hidden" : 1 ,
            }
        ] ,
        "Salary Component" :[
            {
                "fieldname" : "salary_effect" ,
                "fieldtype" : "Check" ,
                "label"     : _("Salary Effect") ,
                "insert_after" : "remove_if_zero_valued" ,
            } ,
            {
                "fieldname" : "absent" ,
                "fieldtype" : "Check" ,
                "label"     : _("Absent") ,
                "insert_after" : "salary_effect" ,
                "depends_on" : "eval: doc.hours == 0 && doc.salary_effect == 1"
            } ,
            {
                "fieldname" : "hours" ,
                "fieldtype" : "Check" ,
                "label"     : _("Hours") ,
                "insert_after" : "absent" ,
                "depends_on" : "eval: doc.absent == 0 && doc.salary_effect == 1"
            } ,
            {
                "fieldname" : "percent" ,
                "fieldtype" : "Float" ,
                "label"     : _("Percent" ),
                "insert_after" : "hours" ,
                "depends_on" : "eval: doc.hours==1 || doc.absent==1 ;" ,
                "mandatory_depends_on" : "eval: doc.hours==1 || doc.absent==1 ;"
            } ,
            {
                "fieldname" : "is_account_total_in_salary_effect" ,
                "fieldtype" : "Check" ,
                "label"     : _("Is Account Total In Salary Effect") ,
                "insert_after" : "percent" ,
            } ,
            {
                "fieldname" : "is_salary_structure_assignment_componant" ,
                "fieldtype" : "Check" ,
                "label"     : _("Is Salary Structure Assignment Componant") ,
                "insert_after" : "is_account_total_in_salary_effect" ,
            } ,
            {
                "fieldname" : "ssa_name" ,
                "fieldtype" : "Data" ,
                "label"     : _("SSA Name") ,
                "insert_after" : "is_salary_structure_assignment_componant" ,
                "depends_on" : "eval: doc.is_salary_structure_assignment_componant ==1 ;" ,
                "mandatory_depends_on" : "eval: doc.is_salary_structure_assignment_componant ==1 ;" ,
            } ,
        ],
        "Bank" : [
            {
                "fieldname" : "salary_slip_export_configuration",
                "fieldtype" : "Section Break" ,
                "label"     : "Salary Slip Export Configuration" ,
                "insert_after" : "bank_transaction_mapping" ,
                "collapsible" : 1 ,
            } ,

            {
                "fieldname" : "bank_salary_slip_mapping" ,
                "fieldtype" : "Table" ,
                "label"     : "Bank Salary Slip Mapping" ,
                "options" : "Bank Salary Slip Mapping" ,
                "insert_after" : "salary_slip_export_configuration"
            } ,
        ] ,
        
    }
    return custom_fields
