import frappe
U = "fp-test-faculty@example.com"
def run():
    if not frappe.db.exists("User", U):
        frappe.get_doc({"doctype":"User","email":U,"first_name":"FP Test","last_name":"Faculty","user_type":"Website User","send_welcome_email":0}).insert(ignore_permissions=True)
    frappe.get_doc("User", U).add_roles("slcm_Faculty")
    frappe.db.set_value("Faculty", 726, "user_id", U)
    frappe.db.commit()
    from werkzeug.test import EnvironBuilder
    from werkzeug.wrappers import Request
    frappe.local.request = Request(EnvironBuilder(path="/", headers={"Host": "slcm.local"}).get_environ())
    frappe.local.request_ip = "127.0.0.1"
    from frappe.sessions import Session
    s = Session(user=U, resume=False, full_name="FP Test Faculty", user_type="Website User")
    frappe.db.commit()
    print("SID", s.sid)
